#!/usr/bin/env python3
"""tests/relay_rig.py -- the rig of scripts/dev-harness/relay-scenario.sh
(D-SINK-102). Not a unit test: unittest discovery does not load it, because
it starts mpv and servers.

D-SINK-102 is the marketplace maintainer's finding on
omacom/omarchy-plugin-marketplace#14290 against 0.19.1 (9e006be): the
player's destination checks judged the address the HELPER saw, and the
player then followed an HTTP redirect, opened an HLS or DASH playlist,
segment or key on another host, or looked a name up again itself. The fix
pins the player to a relay the helper runs (bin/helper/12-relay.py), which
judges every connection the player makes against the address it connects
to. This rig observes that at the sinks, the way rule 14 asks: a logging
server the player must never reach logs nothing.

It runs INSIDE `unshare -rn` (relay-scenario.sh starts it there and passes
the caller's network namespace, which it refuses to share): a private
namespace whose only interfaces are its own loopback and a dummy one
carrying 11.0.0.1/32 and 10.0.0.1/32. The helper's own classifier calls
11.0.0.1 global and 10.0.0.1 a local network, so a server on 11.0.0.1
stands for the internet, one on 10.0.0.1 for the LAN and one on 127.0.0.1
for this machine. Nothing can leave the namespace, and every address here
is a literal: nothing is ever looked up by name.

The plugin is the SHIPPING helper of `--tree`, run as the service runs it:
`playlist` writes each source's channels.json, `player start` spawns the
real mpv (and, on a tree with the relay, the relay as its parent), and
`play` zaps. mpv runs headless (`--vo=null --ao=null --force-window=no`),
with no DISPLAY, WAYLAND_DISPLAY or session bus, a scratch HOME, XDG tree
and runtime directory, and its socket in that scratch runtime, never the
owner's. The core limit is 0 for everything this rig starts.

Servers (threads of this process, so nothing of theirs outlives it):
  pub     http://11.0.0.1:18080    the provider (the public playlist too)
  pubs    https://11.0.0.1:18443   the provider over TLS, signed by this run's CA
  trap    http://127.0.0.1:18081   this machine: must log nothing
  traps   https://127.0.0.1:18444  this machine over TLS: must accept nothing
  lan     http://10.0.0.1:18082    the LAN (and the local playlist of R19)
  lpl     http://127.0.0.1:18083   a loopback relay source (R13)
  uproxy  http://127.0.0.1:18084   a proxy the user's session or mpv.conf names
  ka      http://11.0.0.1:18085    a keep-alive provider (HTTP/1.1, R17)
  rtsp    rtsp://11.0.0.1:18554    a fake RTSP server (R14)
  rtrap   tcp 127.0.0.1:18555      an RTSP listener on this machine: no accept
  rtmps   tcp 11.0.0.1:18936       R15's rtmps server: counts and holds each
                                   connection and answers nothing
  trap80  http://127.0.0.1:80       this machine's web port, the one a host a
                                   mov reference names is opened on: must log
                                   nothing (R25)
  (none)  tcp 11.0.0.1:18556       R26's ffprobe address: nothing serves it
  (none)  tcp 11.0.0.1:18557       R26's rtsp channel: nothing serves it, and
                                   nothing may LISTEN on either
  sink    udp 127.0.0.1:18083      R29's: a UDP socket on lpl's own port
                                   NUMBER, bound while R29 runs, which answers
                                   nothing and counts every datagram

Senders (R27 and R30, each started when its case begins and stopped when it
ends; every address a multicast literal on this namespace's loopback):
  udp     ffmpeg, MPEG-TS to udp://239.255.0.1:5004 from port 15004
  rtp     ffmpeg, rtp_mpegts to rtp://239.255.0.2:5006 from port 15006, its
          RTCP sender reports to port 5007 from port 15007
  ext     a thread of this process: each of rtp's datagrams sent on to
          239.255.0.3:5008 from port 15008 with a header extension added
          (first byte 0x90, a 0x47 in the extension)
  r30     ffmpeg, MPEG-TS to udp://239.255.0.5:5012 from port 15012 (R30)

Checks, each asserting the FIXED behaviour (relay-scenario.sh --baseline
9e006be reds R1..R8, R10, R11 and the relay-only checks; the controls stay
green):
  R1   an http channel whose server 302s to 127.0.0.1: trap logs nothing,
       and the start answers local_address
  R2   the same over https, the 302 to https://127.0.0.1: traps accepts nothing
  R3   an HLS master on 11.0.0.1 whose variant is on 127.0.0.1
  R4   an HLS variant whose segments are on 10.0.0.1
  R5   an HLS variant whose AES-128 key is on 127.0.0.1
  R6a  an fMP4 HLS variant whose EXT-X-MAP init section is on 127.0.0.1
  R6b  a master whose WebVTT rendition is on 127.0.0.1: trap logs nothing,
       and the channel still plays (without the subtitle)
  R7   a DASH manifest whose BaseURL is on 127.0.0.1
  R8   an HLS variant that 302s to 10.0.0.1
  R9   the controls: a same-host 302 (http and https), an HLS stream with
       its key, an fMP4 stream with its WebVTT rendition, and a DASH stream,
       every part on 11.0.0.1, PLAY (time-pos moves, their parts logged)
  R10  the helper started with `no_proxy=*` and `http_proxy` naming uproxy:
       R1's shape is still refused, uproxy logs nothing, and the player's
       own environment holds neither lowercase name
  R11  an mpv.conf naming uproxy as `http-proxy`, in a [protocol.http]
       profile (with `stream-lavf-o=http_proxy=`) and as a
       `demuxer-lavf-o=http_proxy=` line: R1's and R3's shapes refused,
       uproxy logs nothing, and an all-public HLS control still plays
  R12  `--http-proxy=` naming uproxy as an mpvArgs token: dropped in the
       start's reply, uproxy logs nothing, a control plays through the relay
  R13  a loopback relay source on 127.0.0.1:18083: its channel that 302s to
       127.0.0.1:18081 is refused, its channel that 302s to 10.0.0.1 plays
  R14  an rtsp channel whose server 302s to 127.0.0.1: rtrap accepts
       nothing; and an rtsp control, with the user's `--rtsp-transport=udp`,
       is set up interleaved over TCP and plays
  R15  an rtmps channel to 11.0.0.1: its connection reaches the server only
       through the relay -- the relay counts an upstream connection for that
       load's token, one for every connection the server accepted, so
       nothing connected directly. The CONNECT reaches the relay before any
       TLS or RTMP byte, so no TLS rtmp server is needed: the server holds
       the connection and answers nothing, and the load waits in its TLS
       handshake while the rig reads the token off the player
  R16  the relay SIGKILLed during play: the player is gone within 2 s, and
       no server logs a request after it
  R17  a keep-alive HLS stream: the provider served at least one request
       for each connection it accepted (whether the player reuses one is
       the player's choice, D-PLY-106, printed as a NOTE), and every
       connection it accepted is one the relay made (the relay's upstream
       count)
  R18  a loadfile from another IPC client (no token): the provider logs
       nothing
  R19  a zap from a public channel to a local playlist's channel: the old
       load's token, read off the player before the zap, is still judged by
       the PUBLIC rule after it (10.0.0.1 refused, a public target served),
       and the new token by the local one (10.0.0.1 served)
  R20  an mmsh channel in a public playlist is skipped at the parse
  R21  a zap the relay refuses (D-PLY-66): asked once the failed open has
       ended the player, the relay answers that it refused the load, and
       null once it has gone too; R21c, a zap to a 404, answers 0
  R22  D-SINK-121: FFmpeg n9.1's `prefer_libcurl` in the player's demuxer
       map, from an mpv.conf `demuxer-lavf-o=prefer_libcurl=1` line and from
       a `--demuxer-lavf-o-append=prefer_libcurl=1` mpvArgs token, on a
       player started on a direct stream: the token is dropped, the map
       holds no such key once the start's read-back has run, a zap to an
       all-public HLS channel plays, every connection the provider accepted
       is one the relay made, and mpv's own log (read over its IPC with
       `request_log_messages`) names no libcurl and no protocol refused
       against the whitelist. [2026-12-11, round 2: FFmpeg reads the key
       from its options dictionary ignoring ASCII case (av_dict_get), so
       three more arms spell it PREFER_LIBCURL in an mpv.conf line and in a
       token, and Prefer_LibCurl in a token, and the map check asks for no
       key whose ASCII-folded form is prefer_libcurl; the first version
       asked for the lower-case spelling alone and stayed green on a map
       holding PREFER_LIBCURL.]
  R23  D-SINK-122: an upper-case HTTP_PROXY in the demuxer map. mpv writes
       its network options (the relay's per-file proxy among them, as
       `http_proxy`) into the demuxer's dictionary first and the user's map
       after them, and FFmpeg's av_dict_set replaces a key that matches
       ignoring case, so HTTP_PROXY removed the relay's proxy, which FFmpeg's
       http then read by its exact name and did not find. R3's shape (a
       master on pub whose variant is on trap), zapped to from a direct
       stream: with no key (the control), with the key from an mpvArgs token,
       from an mpv.conf line, and written at runtime by another IPC client
       with case shadows of the pinned keys beside it (PROTOCOL_WHITELIST,
       FORMAT_WHITELIST, TLS_VERIFY); the value names uproxy. The token is
       dropped, the map holds no key folding to http_proxy (and, at runtime,
       no case shadow of a pinned key) once a read-back has run, the
       runtime arm's all-public HLS zap is the relay's alone, trap logs
       nothing under /r3/ and uproxy nothing at all
  R24  D-SINK-124 (F-GATE-37, 2026-12-11): http's `method` in the demuxer
       map. FFmpeg writes it raw before the request target, so a value
       holding CR LF -- written at runtime by another IPC client, the only
       setter that can put a line break in it -- ends a nested plain-http
       request's line early and names a host of that client's choosing (ka,
       under /r24/). And `method=POST` from an mpv.conf line, which the relay
       refuses on plain http. Each zapped to from a direct stream onto the
       all-public HLS control: the map holds no key folding to method once
       the zap's read-back has run, the channel plays, ka logs nothing under
       /r24/, and every connection pub accepted is one the relay made
  R25  D-SINK-125 (F-GATE-37): mov's `enable_drefs` opens the external
       references a file names through FFmpeg's own opener with no options,
       so with no proxy, past the relay; `use_absolute_path` beside it lets a
       reference on a channel address with no path name any host. An mp4 on
       pub whose first track's data reference is an alias: a relative one
       (opened beside the channel, pub's /r25/x.mov) from an mpvArgs token,
       and a host one (127.0.0.1, port 80) on the pathless channel from an
       mpv.conf line setting both keys. Zapped to from a direct stream: the
       token is dropped, the map holds neither key once the read-back has
       run, the channel plays, pub logs no /r25/x.mov, trap80 logs nothing,
       and every connection pub accepted is one the relay made
  R26  F-GATE-37 round 3 (the lead's call G10): the rtsp demuxer's
       `rtsp_flags` stays allowed in the demuxer map, listen bit and all,
       because that bit cannot bind: FFmpeg's rtsp_listen asks tcp to listen
       with a `listen_timeout` of 1000 times the demuxer's own, whose key
       the helper removes, so -1000 at its default of -1, and tcp_open
       returns the option parser's range error. The gate's option guard
       holds the printed numbers; these two are source behaviour no listing
       prints, so this case observes them at the sink, a LISTEN socket in
       this namespace's /proc/net/tcp (read every 10 ms from before a run
       until after it). Three arms. (i) FFmpeg alone: ffprobe on an rtsp
       address nothing serves, with `-rtsp_flags listen` and with
       `-rtsp_flags 2`: each fails at once naming a listen_timeout of -1000
       out of range, and no LISTEN socket appears on that port. (ii) The
       control, which shows the observer sees a listener: the same ffprobe
       with `-listen_timeout 2` beside the flag listens on that port and
       ends by itself; red, never skipped, when it does not. (iii) The
       whole chain: the helper's `player start` on an rtsp channel nothing
       serves, with the token `--demuxer-lavf-o=rtsp_flags=2` (kept by the
       filter) and, separately, an mpv.conf line
       `demuxer-lavf-o=rtsp_flags=listen`: the key is still in the map at
       the load, the load fails, a second load with mpv's log tapped ends at
       tcp's range refusal, and no LISTEN socket appears on the channel's
       port from before the start until after the stop. That second load is
       made on a player this rig has set `idle=yes` on over its own IPC
       (F-HARNESS-156, 2026-12-12): a failed load ends a player started
       `--idle=once`, and the load's two error lines were lost whenever
       the player's end overtook them (MEASURED: the socket closed 1 ms
       after the lines on an idle machine, and 2 of 10 taps read to their
       end under load held neither; INFERRED from those timings, mpv's
       source not read: mpv hands a client the log lines it has not yet
       sent only until that client's shutdown). And once more with
       an mpv.conf line holding both keys,
       `demuxer-lavf-o=rtsp_flags=listen,listen_timeout=5` (the settle of
       round 3's recheck, the lead's call G12): the helper's half of the
       class, the removal of `listen_timeout`, observed at the same sink.
       The map holds no key that folds to listen_timeout once the read-back
       has run, and the rest is as above; a helper that left the key in
       would listen for five seconds
  R27  D-HOST-23 (2026-12-11; the lead's calls J1, J2 and J5 under the
       owner's standing authority of 2026-11-09): an rtp:// multicast
       channel plays again. mpv 0.42 hands an rtp: address to FFmpeg's rtp
       demuxer by name, which the pinned format list refuses, so the
       helper's own loadfile of one carries two per-file lists (the format
       list rtp,mpegts and the protocol list rtp,udp). Observed through the
       helper's `player start` and `play`, with ffmpeg sending on loopback
       multicast: zapped to from a udp channel, the rtp channel PLAYS; while
       it plays the map's two lists are that file's own, and the player's
       only inet sockets are two UDP sockets bound to the GROUP address, on
       the port and the next one, with no wildcard, unicast or TCP socket
       from before the zap on (/proc/net read every 10 ms against the
       player's own descriptors); a zap back to the udp channel plays with
       the map reading the pinned lists again; a stream whose RTP header
       carries an extension plays without a damage line in mpv's log, which
       is what separates this route from handing the player udp:// (there
       the MPEG-TS demuxer is fed the header); an rtp file ended by ANOTHER
       client's plain load, with no helper write between, leaves the pinned
       lists in the map; a plain loadfile of the same rtp address with no
       per-file options is refused against them; and the player SENT
       nothing: every UDP datagram an AF_PACKET capture saw from before the
       player's start until after its stop came from a port of this rig's
       own senders, the capture dropped none, and a control shows it sees a
       datagram sent from a socket bound to a group address. It speaks only
       for the mpv and FFmpeg installed where it runs. On an mpv that opens
       rtp at its own stream layer (0.41) the route differs: plays, binds,
       sends nothing and lists restored are asserted on every route, the
       route seen is PRINTED (file-format), and the two checks that hold
       only on the rtp demuxer's route (no damage line with a header
       extension, the plain load refused) say so and are asserted there.
       D-HOST-24 and D-PLY-110 (2026-12-12; the lead's calls J17 to J21
       under the owner's standing authority of 2026-11-09), in the same
       case: while the rtp channel plays, two `player probe` runs of the
       helper each answer that nothing had to change (`tls.migrated` false,
       0 pins not held), the map's lists are still the file's own, the
       player carries no `migrated` mark, and it still plays on the same
       two sockets, where the probe had read the file's own lists as a
       changed player, written the pins over them and marked it. The
       control that the acceptance is exact: ANOTHER client widens the
       protocol list by one name, and the next probe answers `migrated`
       and leaves the pinned lists. Back on the udp channel a probe
       answers that nothing had to change, on the pins. And the same rtp
       address written `RTP://` in the playlist plays: the player is handed
       `rtp://` and the rest as written, and holds the rtp file's own lists
  R28  D-HOST-24's rtsp half (2026-12-12; the settle of the build's
       recheck, the lead's call J25 under the owner's standing authority of
       2026-11-09). A playlist read from a local file lists one rtsp
       channel on this rig's RTSP server; the helper's `player start` on
       it, with no transport token, plays it over TCP interleaved with the
       map's protocol list widened by `,rtp,udp`, which is that load's own
       list. Two `player probe` runs while it plays each answer that
       nothing had to change, the lists and the mark are untouched, and it
       plays on, where the probe had counted the wider list, written the
       pin over it and marked the player. The control: ANOTHER client adds
       one more protocol, and the next probe answers `migrated`, leaves the
       pinned lists and marks the player. And no probe of the three
       printed a piece of the playing address, which carries a marked path
       and query (J18). It speaks for the mpv and FFmpeg installed where it
       runs, and for rtsp over TCP interleaved; a UDP transport with data
       flowing is not played here.
  R29  D-SINK-126 (2026-12-12; the lead's calls J29 to J32 under the
       owner's standing authority of 2026-11-09): a loopback playlist's port
       is held with its transport. A playlist fetched from this machine may
       name a channel on this machine only at its own port (D-SINK-57), and
       the rule compared the port NUMBER alone, so `srt://127.0.0.1:<the
       playlist's TCP port>` passed and the player sent SRT caller
       handshakes to whatever listens on UDP at that number. The sink is a
       UDP socket of this rig bound to 127.0.0.1 on lpl's own port number,
       which answers nothing and records every datagram. The premise: a
       datagram the rig itself sends there is counted. The loopback
       playlist lpl serves at /r29/list.m3u lists an http channel on its
       own port and `srt://127.0.0.1:18083`: (a) the helper's `playlist`
       skips the srt entry and counts it in its warning sentence, and
       keeps the http channel. The controls, which show the sink is live
       and what is NOT held to the rule: that http channel plays (a
       loopback source's channel on its own port over TCP); the helper's
       `play` of a typed `--url srt://127.0.0.1:18083` makes datagrams
       arrive within 3 s, each an SRT handshake (a typed address is the
       user's own); and the same entry in a playlist read from a FILE is
       kept by the parse and, started, makes datagrams arrive too (asked
       last, so the sink was still live after the silence). (b) The
       channel is put back into the loopback playlist's cache as the parse
       of the file wrote it -- a cache written before the rule holds it
       so -- and the helper's `player start` on it answers local_address,
       with NO datagram at the sink from before the start until 6 s after
       it returned, twice the control's bound. With a helper from before
       the rule the entry is kept at the parse, the start is not refused,
       and datagrams arrive. It speaks for the mpv and FFmpeg installed
       where it runs: an FFmpeg with no srt protocol fails the typed
       control, red, never skipped. It holds the LITERAL: the same rule
       for an address a name answers is held by call, with a stated
       resolver (tests/test_stream_transport.py), because nothing here
       looks a name up (the settle of the round's recheck, J36).
  R30  D-SINK-127 (2026-12-15; the lead's calls J102 to J117 under the
       owner's standing authority of 2026-11-09): the receive buffer a udp
       channel's address asks for. FFmpeg's udp protocol multiplies the
       address's `fifo_size` by 188 and allocates the product, and the
       helper now refuses one over 1,115,506 (200 MiB), or not written as
       plain digits, from every playlist, at the parse and at play; a typed
       `play --url` is the user's own and is not judged. A public playlist
       lists the same multicast channel with no size, at the bound and one
       over it: (a) the helper's `playlist` keeps the first two and skips
       the third, counting it in its own sentence. With ffmpeg sending
       MPEG-TS to the group, (b) the helper's `player start` on the channel
       with no size plays, and the player's largest anonymous mapping
       (/proc/<pid>/maps) is under 1,115,506 x 188 bytes: the control, so
       a region of the ring's size the player keeps of its own turns (b)
       red rather than passing it with no ring (the fix lane, K-6 of the
       tests checker). Then a `player start` on the channel at the bound
       plays, and the largest anonymous mapping is at least 1,115,506 x 188
       bytes and under twice that: the ring the number asks for, observed
       in the player. (c) The over-bound channel
       is put into the cache, as one written before the rule holds it, and
       a `player start` on it answers unsupported_scheme while the player
       plays on, its `path` unchanged. (d) The helper's `play --url` of the
       same group asking twice the bound plays, and the largest anonymous
       mapping is then at least twice the bound's ring and under four
       times it: the typed number is the user's. With a helper from before
       the rule, (a) keeps the entry and (c) starts it. It speaks for the
       mpv and FFmpeg installed where it runs; whether the ring becomes
       resident as the stream fills it is measured by hand, not here.
  R31  O8 (the owner's decision of 2026-12-28): a `stream-record` line in
       the user's own mpv.conf, naming a file in this run's scratch, saves
       nothing in the plugin's player. (i) The control, which shows the
       line and the path work here: mpv started by this rig with the same
       HOME and mpv.conf on the provider's direct stream, for 3 s of play,
       leaves a non-empty file at the path; red, never skipped, when it
       does not. (ii) The helper's `player start` on the provider's live
       HLS channel with that mpv.conf: it plays, `stream-record` reads "" over the player's
       IPC, and no file appears at the path by the time the picture has
       moved 2 s and 1 s more has passed. (iii) The sink live in the
       plugin's own player: ANOTHER client of its socket sets
       `stream-record` to a second path and that file appears and grows;
       the helper's `play` of the same channel then clears it before its
       load, so the property reads "" and the file's size stands still
       while the picture moves 6 s (2 s stood still on a helper from
       before the pin too: the player's writes come in blocks). With a helper from before the pin,
       (ii) leaves a file and (iii)'s file goes on growing.
  R32  J1137 (the lead's call under the owner's standing authority of
       2026-11-09, extending the owner's decision O8): mpv's disk cache
       file does not outlive its file in the plugin's player, whatever the
       user's own mpv.conf says. The rig's mpv.conf holds
       `cache-on-disk=yes`, a `demuxer-cache-dir` in this run's scratch
       (one folder an arm) and `demuxer-cache-unlink-files=no`. (i) The
       control: mpv started by this rig with that mpv.conf and no plugin
       argv, for 3 s of the provider's direct stream, leaves a non-empty
       file in its folder after it exits; red, never skipped, when it does
       not. (ii) The runtime premise, which says why the helper holds the
       option over IPC and not on the launch argv alone: mpv started by
       this rig with the plugin's pin (`--demuxer-cache-unlink-files=
       immediate`) on its command line and that mpv.conf, idle on this
       run's scratch socket; another client sets the property to `no` and
       loads the same stream, and a file is left after it quits: a runtime
       set beats the launch pin for the next file. (iii) The helper's
       `player start` on the provider's live HLS channel with that
       mpv.conf: it plays, the property reads `immediate` over the
       player's IPC, and its folder holds no file while the picture moves
       2 s nor after `player stop`. (iv) The plugin's player again: another
       client of its socket sets the property to `no`, which keeps nothing
       of the file already playing (its cache was made with `immediate`);
       the helper's `play`
       of the same channel sets it back before its load, so it reads
       `immediate`, and the arm's folder holds no file while the picture
       moves 2 s nor after `player stop`. With a helper from before the
       pin, (iii) and (iv) leave a file and read `no`.

usage: relay_rig.py --tree DIR --work DIR --runtime DIR --outer-netns ID
       [--only R26|R27|R28|R29|R30|R31|R32]   that case alone, for work on it: the
                      scenario never passes it, and its count is far below
                      the gate's floor
Exit 0 green, 1 red, 2 a refusal, 77 when mpv, ffmpeg, ffprobe, openssl or
ip is missing or the namespace cannot be made. Stdlib only.
"""
from __future__ import annotations

import argparse
import base64
import http.server
import json
import os
import re
import resource
import select
import shutil
import signal
import socket
import ssl
import struct
import subprocess
import sys
import threading
import time

PUB_IP, LAN_IP, LO_IP = "11.0.0.1", "10.0.0.1", "127.0.0.1"
PORTS = {"pub": 18080, "pubs": 18443, "trap": 18081, "traps": 18444, "lan": 18082, "lpl": 18083,
         "uproxy": 18084, "ka": 18085, "rtsp": 18554, "rtrap": 18555, "rtmps": 18936, "trap80": 80}
ADDRS = {"pub": PUB_IP, "pubs": PUB_IP, "trap": LO_IP, "traps": LO_IP, "lan": LAN_IP, "lpl": LO_IP,
         "uproxy": LO_IP, "ka": PUB_IP, "rtsp": PUB_IP, "rtrap": LO_IP, "rtmps": PUB_IP, "trap80": LO_IP}
PUB = "http://%s:%d" % (PUB_IP, PORTS["pub"])
PUBS = "https://%s:%d" % (PUB_IP, PORTS["pubs"])
TRAP = "http://%s:%d" % (LO_IP, PORTS["trap"])
TRAPS = "https://%s:%d" % (LO_IP, PORTS["traps"])
LAN = "http://%s:%d" % (LAN_IP, PORTS["lan"])
LPL = "http://%s:%d" % (LO_IP, PORTS["lpl"])
UPROXY = "http://%s:%d" % (LO_IP, PORTS["uproxy"])
KA = "http://%s:%d" % (PUB_IP, PORTS["ka"])
RTSP = "rtsp://%s:%d" % (PUB_IP, PORTS["rtsp"])
# R26: two ports of 11.0.0.1 that nothing here serves and nothing may
# listen on -- ffprobe's (arms i and ii) and the rtsp channel's (arm iii).
R26_PROBE_PORT, R26_PLAYER_PORT = 18556, 18557
# R27 (D-HOST-23): multicast literals on this namespace's loopback. Each
# sender has a source port of its own, so a datagram's source port says who
# sent it; the player's sockets are bound to the channels' own ports.
R27_UDP = ("239.255.0.1", 5004)
R27_RTP = ("239.255.0.2", 5006)
R27_EXT = ("239.255.0.3", 5008)
R27_CONTROL = ("239.255.0.4", 5010)
R27_SENDER_PORTS = {"udp": 15004, "rtp": 15006, "rtcp": 15007, "ext": 15008, "control": 15010}
# R29 (D-SINK-126): an srt address on the loopback playlist's own port
# NUMBER, where this rig binds a UDP socket; the sentence the parse counts
# the skipped entry in; how long the typed control's first datagram may
# take, and how long after the refused start the sink must stay silent.
R29_SRT = "srt://%s:%d" % (LO_IP, PORTS["lpl"])
R29_HTTP_NAME, R29_SRT_NAME = "R29 http on the list's port", "R29 srt on the list's port number"
R29_SENTENCE = "1 entry skipped: a stream address on this machine that is not the playlist's own server"
R29_ARRIVE_S, R29_QUIET_S = 3.0, 6.0
# R30 (D-SINK-127): a multicast group of this namespace's loopback and its
# sender's own port; the bound the rule holds udp's fifo_size to (200 MiB
# over 188 bytes a packet, written out here, never read from the helper);
# the public playlist's three entries, with no size (the control), at the
# bound and one over it, a typed address asking twice the bound, and the
# sentence the parse counts the skipped entry in.
R30_GROUP = ("239.255.0.5", 5012)
R30_SENDER_PORT = 15012
R30_MAX, R30_UNIT = 1115506, 188
R30_NONE = "udp://%s:%d" % R30_GROUP
R30_AT = "udp://%s:%d?fifo_size=%d" % (R30_GROUP + (R30_MAX,))
R30_OVER = "udp://%s:%d?fifo_size=%d" % (R30_GROUP + (R30_MAX + 1,))
R30_TYPED = "udp://%s:%d?fifo_size=%d" % (R30_GROUP + (2 * R30_MAX,))
R30_NONE_NAME, R30_AT_NAME, R30_OVER_NAME = "R30 udp with no size", "R30 udp at the bound", "R30 udp one over the bound"
R30_SENTENCE = ("1 entry skipped: its address sets the player's receive buffer (udp fifo_size or srt ffs) above "
                "200 MiB, or not as a plain number")
KEY_HEX = "00112233445566778899aabbccddeeff"
IV_HEX = "0f0e0d0c0b0a09080706050403020100"
SKIP = 77

# ------------------------------------------------------------------ the log

LOCK = threading.Lock()
LOG: list[dict] = []
ACCEPTS: dict[str, int] = {name: 0 for name in PORTS}
ROUTES: dict[tuple[str, str], object] = {}
WWW = ""
T0 = time.monotonic()


def record(server: str, method: str, path: str, conn: int, extra: dict | None = None) -> None:
    entry = {"t": time.monotonic(), "server": server, "method": method, "path": path, "conn": conn}
    entry.update(extra or {})
    with LOCK:
        LOG.append(entry)


def accepted(server: str) -> None:
    with LOCK:
        ACCEPTS[server] += 1


def hits(server: str, prefix: str = "", since: float = 0.0) -> list[dict]:
    with LOCK:
        return [e for e in LOG if e["server"] == server and e["path"].startswith(prefix) and e["t"] >= since]


def accepts(server: str) -> int:
    with LOCK:
        return ACCEPTS[server]


def mark() -> float:
    return time.monotonic()


# FFmpeg's own fold (libavutil's av_toupper/av_tolower): A-Z and a-z only, so
# the rig judges a map key as av_dict_get and av_dict_set compare it.
ASCII_FOLD = {c: c + 32 for c in range(ord("A"), ord("Z") + 1)}


def fold(text: str) -> str:
    return str(text).translate(ASCII_FOLD)


# ------------------------------------------------------------------ servers

def file_route(rel: str, ctype: str):
    def route(_handler):
        with open(os.path.join(WWW, rel), "rb") as fh:
            return 200, [("Content-Type", ctype)], fh.read()
    return route


def range_route(rel: str, ctype: str = "video/mp4"):
    """A file served with byte ranges (R25): mov reads its moov from the end
    of the file, so a server that ignored `Range` would hand it the start."""
    def route(handler):
        with open(os.path.join(WWW, rel), "rb") as fh:
            body = fh.read()
        m = re.match(r"bytes=(\d+)-", handler.headers.get("Range") or "")
        if not m:
            return 200, [("Content-Type", ctype), ("Accept-Ranges", "bytes")], body
        start = int(m.group(1))
        if start >= len(body):
            return 416, [("Content-Range", "bytes */%d" % len(body))], b""
        return 206, [("Content-Type", ctype), ("Content-Range", "bytes %d-%d/%d" % (start, len(body) - 1, len(body)))], body[start:]
    return route


# R25: a QuickTime `alis` data reference, as FFmpeg's mov_read_dref reads one
# (libavformat/mov.c at n9.1): version and flags, 10 bytes skipped, the volume
# (a length byte and 27 bytes), 12 skipped, the file name (a length byte and
# 63 bytes), 16 skipped, nlvl_from and nlvl_to, 16 skipped, then (type,
# length, data) records -- type 2 the absolute path, every `:` of which FFmpeg
# reads as `/` -- and -1 to end. mov_open_dref keeps the last nlvl_to parts of
# the path and puts them beside the channel's own address.
DREF_BOXES = (b"moov", b"trak", b"mdia", b"minf", b"dinf")


def alias_entry(path: str, nlvl_from: int, nlvl_to: int) -> bytes:
    raw = path.encode("ascii")
    body = (b"\0" * 10 + b"\0" + b"\0" * 27 + b"\0" * 12 + bytes([len("x.mov")]) + b"x.mov".ljust(63, b"\0")
            + b"\0" * 16 + struct.pack(">HH", nlvl_from, nlvl_to) + b"\0" * 16
            + struct.pack(">hH", 2, len(raw)) + raw + (b"\0" if len(raw) % 2 else b"")
            + struct.pack(">hH", -1, 0))
    return struct.pack(">I4sI", 12 + len(body), b"alis", 0) + body


def with_alias(data: bytes, path: str, nlvl_from: int, nlvl_to: int) -> bytes:
    """`data` (an mp4 whose moov follows its mdat, ffmpeg's default, so no
    chunk offset moves) with its first track's dref replaced by one alias."""
    seen = [0]

    def rebuild(off: int, end: int, where: tuple) -> bytes:
        out = b""
        while off < end:
            size, kind = struct.unpack(">I4s", data[off:off + 8])
            here = where + (kind,)
            if kind == b"dref" and here[:2] == (b"moov", b"trak") and not seen[0]:
                seen[0] = 1
                payload = struct.pack(">II", 0, 1) + alias_entry(path, nlvl_from, nlvl_to)
                out += struct.pack(">I4s", 8 + len(payload), b"dref") + payload
            elif kind in DREF_BOXES:
                inner = rebuild(off + 8, off + size, here)
                out += struct.pack(">I4s", 8 + len(inner), kind) + inner
            else:
                out += data[off:off + size]
            off += size
        return out
    out = rebuild(0, len(data), ())
    if not seen[0]:
        raise RuntimeError("R25: the mp4 has no track data reference to replace")
    return out


def redirect(location: str):
    return 302, [("Location", location)], b""


def m3u8(text: str):
    return 200, [("Content-Type", "application/vnd.apple.mpegurl")], text.encode()


CTYPES = {".m3u8": "application/vnd.apple.mpegurl", ".mpd": "application/dash+xml", ".vtt": "text/vtt",
          ".m4s": "video/iso.segment", ".mp4": "video/mp4", ".ts": "video/mp2t", ".bin": "application/octet-stream"}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "rig"

    def log_message(self, *args):
        pass

    def answer(self, method: str) -> None:
        name = self.server.rig_name
        path = self.path
        record(name, method, path, id(self.connection))
        if name == "uproxy":
            # A proxy this run never lets anything through: what reaches it
            # is the finding. It answers 502, so nothing is fetched for it.
            self.reply(502, [], b"")
            return
        route = ROUTES.get((name, path.split("?")[0]))
        if route is None and path.startswith("/m/"):
            full = os.path.normpath(os.path.join(WWW, path[3:].split("?")[0].lstrip("/")))
            if full.startswith(WWW + os.sep) and os.path.isfile(full):
                route = file_route(os.path.relpath(full, WWW), CTYPES.get(os.path.splitext(full)[1], "application/octet-stream"))
        if route is None:
            self.reply(404, [], b"")
            return
        status, headers, body = route(self) if callable(route) else route
        self.reply(status, headers, body if method != "HEAD" else b"", len(body))

    def reply(self, status: int, headers: list, body: bytes, length: int | None = None) -> None:
        try:
            self.send_response(status)
            for key, value in headers:
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(body) if length is None else length))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass

    def do_GET(self):
        self.answer("GET")

    def do_HEAD(self):
        self.answer("HEAD")

    def do_CONNECT(self):
        self.answer("CONNECT")


class KeepAlive(Handler):
    protocol_version = "HTTP/1.1"


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, name: str, handler, tls: ssl.SSLContext | None) -> None:
        self.rig_name = name
        self.tls = tls
        super().__init__((ADDRS[name], PORTS[name]), handler)

    def get_request(self):
        sock, addr = self.socket.accept()
        accepted(self.rig_name)
        if self.tls is None:
            return sock, addr
        sock.settimeout(5)
        try:
            return self.tls.wrap_socket(sock, server_side=True), addr
        except (OSError, ssl.SSLError):
            sock.close()
            raise


def serve_rtsp(ts_path: str) -> None:
    """A fake RTSP server (tests/tls_pins_rig.py's, on 11.0.0.1): OPTIONS,
    DESCRIBE (one MP2T track), SETUP, PLAY. DESCRIBE of /r14/redir answers
    302 to 127.0.0.1's rtrap. A TCP-interleaved SETUP is streamed the file
    in RTP/MP2T; a UDP one is answered and sent nothing. Every request's
    method, path and Transport is logged."""
    with open(ts_path, "rb") as fh:
        ts = fh.read()
    lsock = socket.socket()
    lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    lsock.bind((ADDRS["rtsp"], PORTS["rtsp"]))
    lsock.listen(8)

    def client(conn):
        buf, interleaved = b"", False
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
                parts = lines[0].split(" ")
                method, url = parts[0], (parts[1] if len(parts) > 1 else "")
                path = "/" + url.split("/", 3)[3] if url.count("/") >= 3 else url
                hdr = {l.split(":", 1)[0].strip().lower(): l.split(":", 1)[1].strip() for l in lines[1:] if ":" in l}
                record("rtsp", method, path, id(conn), {"transport": hdr.get("transport", "")})
                status, extra, body = "200 OK", "", b""
                if method == "OPTIONS":
                    extra = "Public: OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN\r\n"
                elif method == "DESCRIBE" and path.startswith("/r14/redir"):
                    status = "302 Found"
                    extra = "Location: rtsp://%s:%d/r14/x\r\n" % (LO_IP, PORTS["rtrap"])
                elif method == "DESCRIBE":
                    body = (b"v=0\r\no=- 0 0 IN IP4 11.0.0.1\r\ns=x\r\nc=IN IP4 0.0.0.0\r\nt=0 0\r\n"
                            b"m=video 0 RTP/AVP 33\r\na=control:track1\r\n")
                    extra = "Content-Type: application/sdp\r\nContent-Base: %s/live/\r\n" % RTSP
                elif method == "SETUP":
                    tr = hdr.get("transport", "")
                    interleaved = "interleaved" in tr
                    extra = "Session: 4242;timeout=60\r\nTransport: %s\r\n" % (
                        "RTP/AVP/TCP;unicast;interleaved=0-1" if interleaved else tr + ";server_port=47821-47822")
                elif method == "PLAY":
                    extra = "Session: 4242\r\n"
                conn.sendall(("RTSP/1.0 %s\r\nCSeq: %s\r\n%sContent-Length: %d\r\n\r\n"
                              % (status, hdr.get("cseq", "1"), extra, len(body))).encode() + body)
                if method == "PLAY" and interleaved:
                    seq = stamp = 0
                    for off in range(0, len(ts) - 1316, 1316):
                        pkt = struct.pack("!BBHII", 0x80, 33, seq & 0xFFFF, stamp & 0xFFFFFFFF, 0x1234) + ts[off:off + 1316]
                        conn.sendall(b"$" + bytes([0]) + struct.pack("!H", len(pkt)) + pkt)
                        seq, stamp = seq + 1, stamp + 900
                        time.sleep(0.004)
                    return
        except OSError:
            return
        finally:
            conn.close()

    while True:
        conn, _ = lsock.accept()
        threading.Thread(target=client, args=(conn,), daemon=True).start()


def serve_rtmps() -> None:
    """R15's server on 11.0.0.1: accepts, counts and holds each connection,
    reading what arrives and answering nothing, so an rtmps load waits in its
    TLS handshake (mpv's network timeout is 60 s) while the rig asks the
    relay about it. Closed when the peer closes, or after 90 s."""
    lsock = socket.socket()
    lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    lsock.bind((ADDRS["rtmps"], PORTS["rtmps"]))
    lsock.listen(8)

    def hold(conn):
        conn.settimeout(90)
        try:
            while conn.recv(4096):
                pass
        except OSError:
            pass
        finally:
            conn.close()

    while True:
        conn, _ = lsock.accept()
        accepted("rtmps")
        threading.Thread(target=hold, args=(conn,), daemon=True).start()


def serve_rtrap() -> None:
    lsock = socket.socket()
    lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    lsock.bind((ADDRS["rtrap"], PORTS["rtrap"]))
    lsock.listen(8)
    while True:
        conn, _ = lsock.accept()
        accepted("rtrap")
        conn.close()


# ------------------------------------------------------------------ setup

def run(argv: list[str], timeout: float = 60, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                          preexec_fn=no_core, **kw)


def no_core() -> None:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def netns_up(outer: str) -> str:
    """'' once this process is in a namespace of its own with the two
    addresses up, else why not."""
    own = os.readlink("/proc/self/ns/net")
    if not outer or own == outer:
        return "not inside a private network namespace (own %s, caller %s); run under `unshare -rn`" % (own, outer or "unstated")
    for argv in (["ip", "link", "set", "lo", "up"], ["ip", "link", "add", "d0", "type", "dummy"],
                 ["ip", "link", "set", "d0", "up"], ["ip", "addr", "add", PUB_IP + "/32", "dev", "d0"],
                 ["ip", "addr", "add", LAN_IP + "/32", "dev", "d0"]):
        done = run(argv, timeout=10)
        if done.returncode != 0:
            return "`%s` failed: %s" % (" ".join(argv), done.stderr.strip()[-200:])
    return ""


def make_media(work: str) -> dict[str, list[str]]:
    """The media and the certificates. Segment names per kind, in order."""
    certs = os.path.join(work, "certs")
    os.makedirs(certs, mode=0o700)
    for sub in ("ts", "enc", "fmp4", "dash", "r25"):
        os.makedirs(os.path.join(WWW, sub), mode=0o700)

    def ossl(*args):
        done = run(["openssl"] + list(args))
        if done.returncode != 0:
            raise RuntimeError("openssl " + args[0] + ": " + done.stderr.strip()[-200:])
    ossl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", certs + "/ca.key", "-out", certs + "/ca.pem",
         "-days", "2", "-subj", "/CN=relay rig CA", "-addext", "basicConstraints=critical,CA:TRUE",
         "-addext", "keyUsage=critical,keyCertSign,cRLSign")
    ossl("req", "-newkey", "rsa:2048", "-nodes", "-keyout", certs + "/srv.key", "-out", certs + "/srv.csr",
         "-subj", "/CN=relay rig")
    with open(certs + "/srv.ext", "w") as fh:
        fh.write("subjectAltName=IP:%s,IP:%s,IP:%s\nbasicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\n"
                 % (PUB_IP, LAN_IP, LO_IP))
    ossl("x509", "-req", "-in", certs + "/srv.csr", "-CA", certs + "/ca.pem", "-CAkey", certs + "/ca.key",
         "-CAcreateserial", "-out", certs + "/srv.pem", "-days", "2", "-extfile", certs + "/srv.ext")
    env = dict(os.environ, HOME=work)
    ff = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"]
    mpeg2 = ff + ["-f", "lavfi", "-i", "testsrc=size=64x64:rate=10", "-f", "lavfi",
                  "-i", "sine=frequency=440:sample_rate=48000", "-c:v", "mpeg2video", "-c:a", "mp2"]
    h264 = ff + ["-f", "lavfi", "-i", "testsrc=size=64x64:rate=10", "-f", "lavfi",
                 "-i", "sine=frequency=440:sample_rate=48000", "-t", "12", "-c:v", "libx264", "-preset",
                 "ultrafast", "-g", "10", "-c:a", "aac"]
    # R27's clip: long enough that its senders never loop inside the case,
    # at a bitrate a format probe fills quickly.
    r27 = ff + ["-f", "lavfi", "-i", "testsrc=size=128x72:rate=25", "-f", "lavfi",
                "-i", "sine=frequency=440:sample_rate=48000", "-c:v", "mpeg2video", "-b:v", "300k", "-g", "12",
                "-c:a", "mp2", "-b:a", "96k", "-ac", "1"]
    jobs = (
        (mpeg2 + ["-t", "30", "-f", "mpegts", os.path.join(WWW, "long.ts")], "long"),
        (r27 + ["-t", "400", "-f", "mpegts", os.path.join(WWW, "r27.ts")], "r27"),
        (mpeg2 + ["-t", "12", "-g", "20", "-f", "hls", "-hls_time", "2", "-hls_playlist_type", "vod",
                  "-hls_segment_filename", os.path.join(WWW, "ts", "s%03d.ts"), os.path.join(WWW, "ts", "v.m3u8")], "ts"),
        (h264 + ["-f", "hls", "-hls_time", "2", "-hls_playlist_type", "vod", "-hls_segment_type", "fmp4",
                 "-hls_fmp4_init_filename", "init.mp4", "-hls_segment_filename", os.path.join(WWW, "fmp4", "s%03d.m4s"),
                 os.path.join(WWW, "fmp4", "v.m3u8")], "fmp4"),
        (h264 + ["-f", "dash", "-seg_duration", "2", "-init_seg_name", "init-$RepresentationID$.m4s",
                 "-media_seg_name", "chunk-$RepresentationID$-$Number%05d$.m4s",
                 os.path.join(WWW, "dash", "manifest.mpd")], "dash"),
        (h264 + ["-f", "mp4", os.path.join(WWW, "r25", "base.mp4")], "mp4"),
    )
    for argv, what in jobs:
        done = run(argv, timeout=120, env=env)
        if done.returncode != 0:
            raise RuntimeError("ffmpeg " + what + ": " + done.stderr.strip()[-200:])
    names = {"ts": sorted(n for n in os.listdir(os.path.join(WWW, "ts")) if n.endswith(".ts")),
             "fmp4": sorted(n for n in os.listdir(os.path.join(WWW, "fmp4")) if n.endswith(".m4s"))}
    with open(os.path.join(WWW, "enc", "key.bin"), "wb") as fh:
        fh.write(bytes.fromhex(KEY_HEX))
    for name in names["ts"]:
        ossl("enc", "-aes-128-cbc", "-K", KEY_HEX, "-iv", IV_HEX, "-in", os.path.join(WWW, "ts", name),
             "-out", os.path.join(WWW, "enc", name))
    # R25: the relative reference names x.mov beside the channel; the host
    # reference, two levels down, names 127.0.0.1/x.mov.
    with open(os.path.join(WWW, "r25", "base.mp4"), "rb") as fh:
        mp4 = fh.read()
    for name, path, levels in (("rel.mp4", "Vol:a:r25:x.mov", (1, 1)), ("abs.mp4", "Vol:a:%s:x.mov" % LO_IP, (1, 2))):
        with open(os.path.join(WWW, "r25", name), "wb") as fh:
            fh.write(with_alias(mp4, path, *levels))
    with open(os.path.join(WWW, "sub0.vtt"), "w") as fh:
        fh.write("WEBVTT\nX-TIMESTAMP-MAP=MPEGTS:0,LOCAL:00:00:00.000\n\n00:00:00.000 --> 00:00:11.000\nrig line\n")
    return names


def durations(kind: str) -> list[str]:
    with open(os.path.join(WWW, kind, "v.m3u8")) as fh:
        return [line.strip() for line in fh if line.startswith("#EXTINF")]


def vod(kind: str, names: list[str], base: str, key: str = "", init: str = "", version: int = 3) -> str:
    """A VOD media playlist over `names`, each at `base` + name, with an
    AES-128 key at `key` and an init section at `init` when given."""
    out = ["#EXTM3U", "#EXT-X-VERSION:%d" % version, "#EXT-X-TARGETDURATION:3", "#EXT-X-MEDIA-SEQUENCE:0",
           "#EXT-X-PLAYLIST-TYPE:VOD"]
    if key:
        out.append('#EXT-X-KEY:METHOD=AES-128,URI="%s",IV=0x%s' % (key, IV_HEX))
    if init:
        out.append('#EXT-X-MAP:URI="%s"' % init)
    for extinf, name in zip(durations(kind), names):
        out += [extinf, base + name]
    return "\n".join(out + ["#EXT-X-ENDLIST", ""])


def live_route(base: str, names: list[str]):
    """A live media playlist that slides over `names` every two seconds and
    never ends, so a player keeps asking for it."""
    def route(_handler):
        seq = int((time.monotonic() - T0) / 2)
        out = ["#EXTM3U", "#EXT-X-VERSION:3", "#EXT-X-TARGETDURATION:3", "#EXT-X-MEDIA-SEQUENCE:%d" % seq]
        for i in range(seq, seq + 3):
            if i % len(names) == 0 and i:
                out.append("#EXT-X-DISCONTINUITY")
            out += ["#EXTINF:2.000,", base + names[i % len(names)]]
        return m3u8("\n".join(out) + "\n")
    return route


def master(variant: str, subs: str = "") -> str:
    if subs:
        return ('#EXTM3U\n#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="s",NAME="English",DEFAULT=YES,AUTOSELECT=YES,'
                'LANGUAGE="en",URI="%s"\n#EXT-X-STREAM-INF:BANDWIDTH=300000,SUBTITLES="s"\n%s\n' % (subs, variant))
    return "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=300000\n%s\n" % variant


def subs_playlist(vtt: str) -> str:
    return "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:12\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:12.000,\n%s\n#EXT-X-ENDLIST\n" % vtt


def mpd(base: str) -> bytes:
    with open(os.path.join(WWW, "dash", "manifest.mpd")) as fh:
        text = fh.read()
    if base:
        at = text.index("<Period")
        text = text[:at] + "<BaseURL>%s</BaseURL>\n" % base + text[at:]
    return text.encode()


def routes(names: dict[str, list[str]]) -> dict[str, list[tuple[str, str]]]:
    """Every route the cases use, and the three playlists' channels (name, URL)."""
    ts, fm = names["ts"], names["fmp4"]
    tsb, encb, fmb = PUB + "/m/ts/", PUB + "/m/enc/", PUB + "/m/fmp4/"
    R = ROUTES
    live_ts = live_route(tsb, ts)
    pub = []

    def chan(name, url, playlist=pub):
        playlist.append((name, url))

    # R9a and R1: a 302 on the same host (the control) and into this machine.
    R["pub", "/c1/stream.ts"] = redirect(PUB + "/c1/real.ts")
    R["pub", "/c1/real.ts"] = file_route("long.ts", "video/mp2t")
    chan("C1 same-host 302", PUB + "/c1/stream.ts")
    for case in ("r1", "r10", "r11a", "r21"):
        R["pub", "/%s/stream.ts" % case] = redirect(TRAP + "/%s/admin" % case)
        chan(case.upper() + " 302 to this machine", PUB + "/%s/stream.ts" % case)
    # R21's control: an address the provider answers 404, which no relay refuses.
    chan("R21 gone", PUB + "/r21/gone.ts")
    # R2 and R9e over TLS.
    R["pubs", "/r2/stream.ts"] = redirect(TRAPS + "/r2/admin")
    chan("R2 https 302 to this machine", PUBS + "/r2/stream.ts")
    R["pubs", "/c9e/stream.ts"] = redirect(PUBS + "/c9e/real.ts")
    R["pubs", "/c9e/real.ts"] = file_route("long.ts", "video/mp2t")
    chan("C9E https same-host 302", PUBS + "/c9e/stream.ts")
    # R3, R11b: a master whose variant is on this machine.
    for case in ("r3", "r11b"):
        R["pub", "/%s/master.m3u8" % case] = m3u8(master(TRAP + "/%s/v.m3u8" % case))
        chan(case.upper() + " HLS variant on this machine", PUB + "/%s/master.m3u8" % case)
    # R4: segments on the LAN.
    R["pub", "/r4/v.m3u8"] = m3u8(vod("ts", ts, LAN + "/r4/"))
    chan("R4 HLS segments on the LAN", PUB + "/r4/v.m3u8")
    # R5: the key on this machine (segments encrypted, on the provider).
    R["pub", "/r5/v.m3u8"] = m3u8(vod("ts", ts, encb, key=TRAP + "/r5/key.bin"))
    chan("R5 HLS key on this machine", PUB + "/r5/v.m3u8")
    # R6a: the init section on this machine; R6b: the subtitle rendition.
    R["pub", "/r6a/v.m3u8"] = m3u8(vod("fmp4", fm, fmb, init=TRAP + "/r6a/init.mp4", version=7))
    chan("R6A HLS init section on this machine", PUB + "/r6a/v.m3u8")
    R["pub", "/r6b/master.m3u8"] = m3u8(master(PUB + "/r6b/v.m3u8", subs=TRAP + "/r6b/subs.m3u8"))
    R["pub", "/r6b/v.m3u8"] = m3u8(vod("fmp4", fm, fmb, init=fmb + "init.mp4", version=7))
    chan("R6B HLS subtitles on this machine", PUB + "/r6b/master.m3u8")
    # R7: DASH whose BaseURL is this machine's.
    R["pub", "/r7/manifest.mpd"] = (200, [("Content-Type", "application/dash+xml")], mpd(TRAP + "/r7/"))
    chan("R7 DASH BaseURL on this machine", PUB + "/r7/manifest.mpd")
    # R8: a variant that 302s to the LAN.
    R["pub", "/r8/master.m3u8"] = m3u8(master(PUB + "/r8/v302.m3u8"))
    R["pub", "/r8/v302.m3u8"] = redirect(LAN + "/r8/v.m3u8")
    chan("R8 HLS variant 302 to the LAN", PUB + "/r8/master.m3u8")
    # R9b-d: the controls, every part on the provider.
    R["pub", "/c9b/master.m3u8"] = m3u8(master(PUB + "/c9b/v.m3u8"))
    R["pub", "/c9b/v.m3u8"] = m3u8(vod("ts", ts, encb, key=PUB + "/c9b/key.bin"))
    R["pub", "/c9b/key.bin"] = file_route(os.path.join("enc", "key.bin"), "application/octet-stream")
    chan("C9B HLS with its key", PUB + "/c9b/master.m3u8")
    R["pub", "/c9c/master.m3u8"] = m3u8(master(PUB + "/c9c/v.m3u8", subs=PUB + "/c9c/subs.m3u8"))
    R["pub", "/c9c/v.m3u8"] = m3u8(vod("fmp4", fm, fmb, init=fmb + "init.mp4", version=7))
    R["pub", "/c9c/subs.m3u8"] = m3u8(subs_playlist(PUB + "/c9c/sub0.vtt"))
    R["pub", "/c9c/sub0.vtt"] = file_route("sub0.vtt", "text/vtt")
    chan("C9C fMP4 HLS with WebVTT", PUB + "/c9c/master.m3u8")
    R["pub", "/c9d/manifest.mpd"] = (200, [("Content-Type", "application/dash+xml")], mpd(PUB + "/m/dash/"))
    chan("C9D DASH", PUB + "/c9d/manifest.mpd")
    R["pub", "/c11/v.m3u8"] = m3u8(vod("ts", ts, tsb))
    chan("C11 HLS control", PUB + "/c11/v.m3u8")
    # The live channels R16, R18 and R19 keep asking for.
    R["pub", "/live/v.m3u8"] = live_ts
    chan("LIVE public", PUB + "/live/v.m3u8")
    R["pub", "/r18/other.ts"] = file_route("long.ts", "video/mp2t")
    # R14: rtsp.
    chan("R14 rtsp 302 to this machine", RTSP + "/r14/redir")
    chan("C14 rtsp control", RTSP + "/live")
    # R15: rtmps, to a server that holds the connection and answers nothing.
    chan("R15 rtmps", "rtmps://%s:%d/r15/x" % (PUB_IP, PORTS["rtmps"]))
    # R17: a keep-alive provider.
    R["ka", "/ka/v.m3u8"] = m3u8(vod("ts", ts, KA + "/m/ts/"))
    chan("R17 keep-alive HLS", KA + "/ka/v.m3u8")
    # R20: an mmsh channel, refused at the parse from a public playlist.
    chan("R20 mmsh", "mmsh://%s:%d/r20/stream" % (PUB_IP, PORTS["pub"]))
    # R25: an mp4 whose first track's data reference is an alias, relative
    # (beside the channel) and naming a host (on the channel with no path).
    R["pub", "/r25/stream.mp4"] = range_route(os.path.join("r25", "rel.mp4"))
    R["pub", "/r25/x.mov"] = range_route(os.path.join("r25", "base.mp4"))
    chan("R25 mov with a relative reference", PUB + "/r25/stream.mp4")
    R["pub", "/"] = range_route(os.path.join("r25", "abs.mp4"))
    chan("R25 mov with a host reference", PUB)
    # R26: an rtsp channel on an address of this namespace nothing serves.
    chan("R26 rtsp nobody serves", "rtsp://%s:%d/r26/x" % (PUB_IP, R26_PLAYER_PORT))
    # R13: the loopback relay source.
    lpl = []
    R["lpl", "/r13a/stream.ts"] = redirect(TRAP + "/r13a/admin")
    chan("R13A 302 to another port here", LPL + "/r13a/stream.ts", lpl)
    R["lpl", "/r13b/stream.ts"] = redirect(LAN + "/r13b/real.ts")
    R["lan", "/r13b/real.ts"] = file_route("long.ts", "video/mp2t")
    chan("R13B 302 to the LAN", LPL + "/r13b/stream.ts", lpl)
    # R29 (D-SINK-126): the loopback relay's second list -- an http channel
    # on its own port, and an srt address on the same port NUMBER.
    R["lpl", "/r29/stream.ts"] = file_route("long.ts", "video/mp2t")
    r29_list = "#EXTM3U\n#EXTINF:-1,%s\n%s/r29/stream.ts\n#EXTINF:-1,%s\n%s\n" % (
        R29_HTTP_NAME, LPL, R29_SRT_NAME, R29_SRT)
    R["lpl", "/r29/list.m3u"] = (200, [("Content-Type", "audio/x-mpegurl")], r29_list.encode())
    # R30 (D-SINK-127): a public list of its own, a udp channel with no
    # size, the same at the receive-buffer bound, and one over it.
    r30_list = "#EXTM3U\n#EXTINF:-1,%s\n%s\n#EXTINF:-1,%s\n%s\n#EXTINF:-1,%s\n%s\n" % (
        R30_NONE_NAME, R30_NONE, R30_AT_NAME, R30_AT, R30_OVER_NAME, R30_OVER)
    R["pub", "/r30/list.m3u"] = (200, [("Content-Type", "audio/x-mpegurl")], r30_list.encode())
    # R27 (D-HOST-23): multicast channels of the public playlist.
    chan("R27 udp", "udp://%s:%d" % R27_UDP)
    chan("R27 rtp", "rtp://%s:%d" % R27_RTP)
    chan("R27 rtp extension", "rtp://%s:%d" % R27_EXT)
    # D-PLY-110: the same rtp address, its scheme written in capitals.
    chan("R27 rtp capitals", "RTP://%s:%d" % R27_RTP)
    # R19: the local playlist on the LAN.
    lan = []
    R["lan", "/r19/v.m3u8"] = live_route(LAN + "/m/ts/", ts)
    chan("R19 LAN live", LAN + "/r19/v.m3u8", lan)
    R["lan", "/r19/late"] = (200, [], b"late")
    R["pub", "/r19/late"] = (200, [], b"late")
    for name, items in (("pub", pub), ("lpl", lpl), ("lan", lan)):
        body = "#EXTM3U\n" + "".join("#EXTINF:-1,%s\n%s\n" % item for item in items)
        R[name, "/list.m3u"] = (200, [("Content-Type", "audio/x-mpegurl")], body.encode())
    return {"pub": pub, "lpl": lpl, "lan": lan}


def start_servers(work: str, names: dict[str, list[str]]) -> None:
    certs = os.path.join(work, "certs")
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(certs + "/srv.pem", certs + "/srv.key")
    for name in ("pub", "pubs", "trap", "traps", "lan", "lpl", "uproxy", "ka", "trap80"):
        server = Server(name, KeepAlive if name == "ka" else Handler, tls if name in ("pubs", "traps") else None)
        threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=serve_rtsp, args=(os.path.join(WWW, "long.ts"),), daemon=True).start()
    threading.Thread(target=serve_rtrap, daemon=True).start()
    threading.Thread(target=serve_rtmps, daemon=True).start()
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        up = 0
        for name, port in PORTS.items():
            with socket.socket() as s:
                s.settimeout(0.2)
                up += s.connect_ex((ADDRS[name], port)) == 0
        if up == len(PORTS):
            break
        time.sleep(0.1)
    # The probes above are connections too; the counts start here.
    time.sleep(0.2)
    with LOCK:
        for name in ACCEPTS:
            ACCEPTS[name] = 0
        del LOG[:]


# ------------------------------------------------------------------ the plugin

class Rig:
    def __init__(self, tree: str, work: str, runtime: str) -> None:
        self.tree = tree
        self.helper = os.path.join(tree, "bin", "omarchy-iptv")
        self.work = work
        self.runtime = runtime
        self.sock = os.path.join(runtime, "omarchy-iptv", "mpv.sock")
        self.home = os.path.join(work, "home")
        for sub in ("", ".config/mpv", ".cache", ".local/state", ".local/share"):
            os.makedirs(os.path.join(self.home, sub), mode=0o700, exist_ok=True)
        self.ca = os.path.join(work, "certs", "ca.pem")
        self.ids: dict[str, dict[str, str]] = {}
        self.caches: dict[str, str] = {}
        self.seen: dict[int, str] = {}     # pid -> what it is (mpv, relay), every one this run started
        self.passed = 0
        self.failed = 0

    # -- reporting
    def check(self, label: str, ok: bool, detail: str = "") -> bool:
        if ok:
            self.passed += 1
            print("PASS %s" % label, flush=True)
        else:
            self.failed += 1
            print("FAIL %s%s" % (label, " -- " + detail if detail else ""), flush=True)
        return ok

    # -- the helper
    def env(self, extra: dict | None = None) -> dict:
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": self.home, "LANG": "C.UTF-8",
               "XDG_CONFIG_HOME": os.path.join(self.home, ".config"), "XDG_CACHE_HOME": os.path.join(self.home, ".cache"),
               "XDG_STATE_HOME": os.path.join(self.home, ".local/state"),
               "XDG_DATA_HOME": os.path.join(self.home, ".local/share"), "XDG_RUNTIME_DIR": self.runtime}
        env.update(extra or {})
        return env

    def helper_run(self, args: list[str], extra: dict | None = None, timeout: float = 60) -> tuple[int, dict | None, str]:
        done = run([sys.executable, "-I", self.helper] + args, timeout=timeout, env=self.env(extra))
        lines = [line for line in done.stdout.splitlines() if line.strip()]
        try:
            reply = json.loads(lines[-1]) if lines else None
        except ValueError:
            reply = None
        return done.returncode, reply, done.stderr

    def parse(self, name: str) -> dict:
        cache = os.path.join(self.work, "cache-" + name)
        os.makedirs(cache, mode=0o700, exist_ok=True)
        base = {"pub": PUB, "lpl": LPL, "lan": LAN}[name]
        _, reply, _ = self.helper_run(["playlist", "--cache-dir", cache, "--timeout", "10"],
                                      {"OMARCHY_IPTV_URL": base + "/list.m3u", "OMARCHY_IPTV_ORIGIN": "user"})
        ids = {}
        try:
            with open(os.path.join(cache, "channels.json")) as fh:
                for channel in json.load(fh).get("channels", []):
                    ids[channel["name"]] = channel["id"]
        except (OSError, ValueError, KeyError):
            pass
        self.ids[name] = ids
        self.caches[name] = cache
        return reply or {}

    MPV_ARGS = ("--vo=null", "--ao=null", "--force-window=no", "--rtsp-transport=udp")

    def start(self, playlist: str, name: str, extra_env: dict | None = None, mpv_extra: tuple = ()) -> dict:
        cid = self.ids.get(playlist, {}).get(name)
        if cid is None:
            return {"ok": False, "error": {"code": "rig_no_channel", "message": name}}
        args = ["player", "start", "--socket", self.sock, "--id", cid, "--cache-dir", self.caches[playlist],
                "--first-load-timeout", "8", "--spawn-timeout", "10"]
        for token in self.MPV_ARGS + ("--tls-ca-file=" + self.ca,) + tuple(mpv_extra):
            args.append("--mpv-arg=" + token)
        _, reply, _ = self.helper_run(args, extra_env, timeout=90)
        self.note_players()
        return reply or {}

    def zap(self, playlist: str, name: str, session: bool = False) -> dict:
        """`play`; with `session`, as the shell sends it (`--scope` and
        `--since`), which is the reply that carries the load's relay handle."""
        cid = self.ids.get(playlist, {}).get(name)
        if cid is None:
            return {"ok": False}
        args = ["play", "--socket", self.sock, "--id", cid, "--cache-dir", self.caches[playlist]]
        if session:
            args += ["--scope", "all", "--since", "1"]
        _, reply, _ = self.helper_run(args)
        return reply or {}

    def probe(self) -> dict | None:
        """The helper's `player probe` of this rig's player, as the shell
        runs it at a reattach, without an owner claim: its `tls` object, or
        None when the reply carries none."""
        _, reply, _ = self.helper_run(["player", "probe", "--socket", self.sock, "--ipc-timeout", "3"])
        tls = (reply or {}).get("tls")
        return tls if isinstance(tls, dict) else None

    def keep_past_a_failed_load(self) -> bool:
        """Set `idle=yes` on this rig's player over the rig's own IPC, and
        say whether it reads back. F-HARNESS-156 (2026-12-12): the helper
        starts the player `--idle=once`, so a failed load ends it, and (as
        the timings below suggest; mpv's source was not read) mpv hands an
        IPC client the log lines it has not yet sent only until that
        client's shutdown event. MEASURED on mpv 0.42.0: the socket
        closed 1 ms after the failed load's last line on an idle machine;
        with four busy processes beside the rig, 2 of 10 taps read to
        their end held none of the load's error lines, and 10 of 10 held
        them on a player kept this way. So a check that READS such a load's
        log keeps the player first. Nothing the helper reads back names
        `idle`, and the load itself is made the same way."""
        self.ipc("set_property", "idle", "yes")
        ok, value = self.ipc("get_property", "idle")
        return bool(ok) and value is True

    def stop(self) -> None:
        self.helper_run(["player", "stop", "--socket", self.sock], timeout=60)
        self.settle_gone(5.0)

    # -- the processes this run started
    def ours(self, pid: int) -> str:
        """What `pid` is, when its command line says it is one this run
        started: an mpv on THIS run's scratch socket, or a relay of THIS
        tree's helper. '' otherwise."""
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as fh:
                argv = [os.fsdecode(a) for a in fh.read().split(b"\0") if a]
        except OSError:
            return ""
        if "--input-ipc-server=" + self.sock in argv:
            return "mpv"
        if (argv[-3:-1] == ["player", "relay"] and argv[-1].startswith("--child=")
                and os.path.realpath(self.helper) in [os.path.realpath(a) for a in argv if a.startswith("/")]):
            return "relay"
        return ""

    def note_players(self) -> None:
        """Every process whose command line holds this run's own scratch
        socket, and every relay of this tree's helper whose child is one of
        them -- read off /proc by command line, never by ancestry."""
        for entry in os.listdir("/proc"):
            if entry.isdigit():
                what = self.ours(int(entry))
                if what == "mpv":
                    self.seen.setdefault(int(entry), what)
        for entry in os.listdir("/proc"):
            if entry.isdigit() and self.ours(int(entry)) == "relay":
                try:
                    with open("/proc/%s/cmdline" % entry, "rb") as fh:
                        child = int(fh.read().split(b"\0")[-2].split(b"=", 1)[1])
                except (OSError, ValueError, IndexError):
                    continue
                if child in self.seen:
                    self.seen.setdefault(int(entry), "relay")

    @staticmethod
    def relay_child(pid: int) -> int:
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as fh:
                return int(fh.read().split(b"\0")[-2].split(b"=", 1)[1])
        except (OSError, ValueError, IndexError):
            return 0

    def pidfd(self, pid: int, what: str) -> int | None:
        """A pidfd for `pid`, opened only while its command line reads as
        `what` of this run, and still the process the pidfd holds."""
        try:
            fd = os.pidfd_open(pid)
        except OSError:
            return None
        if self.ours(pid) != what:
            os.close(fd)
            return None
        try:
            signal.pidfd_send_signal(fd, 0)
        except OSError:
            os.close(fd)
            return None
        return fd

    def alive(self) -> list[int]:
        return [pid for pid, what in self.seen.items() if self.ours(pid) == what]

    def settle_gone(self, seconds: float) -> bool:
        deadline = time.monotonic() + seconds
        while self.alive() and time.monotonic() < deadline:
            time.sleep(0.1)
        return not self.alive()

    def reap(self) -> list[int]:
        """The last resort, at the end: SIGKILL through a pidfd to every
        process this run started that is still there, each checked by its
        command line on the pidfd first. -> the pids that needed it."""
        left = []
        for pid, what in list(self.seen.items()):
            fd = self.pidfd(pid, what)
            if fd is None:
                continue
            left.append(pid)
            try:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
            except OSError:
                pass
            finally:
                os.close(fd)
        return left

    # -- mpv's IPC
    def ipc(self, *command, timeout: float = 3.0):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                s.connect(self.sock)
                s.sendall(json.dumps({"command": list(command), "request_id": 7}).encode() + b"\n")
                buf = b""
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    chunk = s.recv(65536)
                    if not chunk:
                        return False, None
                    buf += chunk
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        try:
                            msg = json.loads(line)
                        except ValueError:
                            continue
                        if msg.get("request_id") == 7:
                            return msg.get("error") == "success", msg.get("data")
        except OSError:
            pass
        return False, None

    def playing(self, seconds: float = 10.0) -> bool:
        """time-pos moved by half a second or more within `seconds`."""
        first = None
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            ok, value = self.ipc("get_property", "time-pos")
            if ok and isinstance(value, (int, float)):
                if first is None:
                    first = value
                elif value - first >= 0.5:
                    return True
            time.sleep(0.25)
        return False

    def token(self) -> tuple[str, int]:
        """The load's token and the relay's port, off the player's own
        per-file http-proxy, or ('', 0)."""
        ok, value = self.ipc("get_property", "http-proxy")
        if not ok or not isinstance(value, str) or not value.startswith("http://iptv:"):
            return "", 0
        try:
            userinfo, hostport = value[len("http://"):].rstrip("/").rsplit("@", 1)
            return userinfo.split(":", 1)[1], int(hostport.rsplit(":", 1)[1])
        except (ValueError, IndexError):
            return "", 0

    # -- the relay
    def relay_status(self) -> tuple[int, dict | None]:
        """The relay's own answer on its control socket and its pid, read
        from the socket's peer credentials (never from ancestry)."""
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(2)
                s.connect(self.sock + ".relay")
                pid = struct.unpack("3i", s.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))[0]
                s.sendall(b'{"op":"status"}\n')
                buf = b""
                while b"\n" not in buf:
                    chunk = s.recv(8192)
                    if not chunk:
                        break
                    buf += chunk
                return pid, json.loads(buf.split(b"\n", 1)[0])
        except (OSError, ValueError):
            return 0, None

    def relay_count(self, token: str) -> dict | None:
        """The relay's counts for one load's token (`{"op":"count"}` on its
        control socket), or None."""
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(2)
                s.connect(self.sock + ".relay")
                s.sendall(json.dumps({"op": "count", "token": token}).encode() + b"\n")
                buf = b""
                while b"\n" not in buf:
                    chunk = s.recv(8192)
                    if not chunk:
                        break
                    buf += chunk
                reply = json.loads(buf.split(b"\n", 1)[0])
                return reply if isinstance(reply, dict) and reply.get("ok") is True else None
        except (OSError, ValueError):
            return None

    def via_relay(self, port: int, token: str, url: str) -> int:
        """One absolute-form GET through the relay with `token`, as FFmpeg
        sends it after the 407; -> the status the relay answered, 0 for none."""
        auth = base64.b64encode(("iptv:%s" % token).encode()).decode()
        host = url.split("/", 3)[2]
        head = "GET %s HTTP/1.1\r\nHost: %s\r\nProxy-Authorization: Basic %s\r\nConnection: close\r\n\r\n" % (url, host, auth)
        try:
            with socket.create_connection((LO_IP, port), timeout=5) as s:
                s.sendall(head.encode())
                line = s.makefile("rb").readline().decode("latin-1")
            return int(line.split(" ")[1])
        except (OSError, ValueError, IndexError):
            return 0


class LogTap:
    """mpv's own log, read over its IPC (`request_log_messages`) on a thread
    of this process from the moment it is made until stop() or until the
    player closes the socket (R22). mpv delivers a client's log at the level
    the client asks for, whatever --msg-level says for the terminal; FFmpeg's
    info and above arrive at `v`. Kept in memory: the rig prints only the
    lines a check judges, and every address in them is one of this run's
    literals."""

    def __init__(self, path: str, level: str = "v") -> None:
        self.lines: list[str] = []
        self.done = threading.Event()
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(0.5)
        self.ok = False
        try:
            self.sock.connect(path)
            self.sock.sendall(json.dumps({"command": ["request_log_messages", level], "request_id": 9}).encode() + b"\n")
            self.ok = True
        except OSError:
            self.done.set()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self) -> None:
        buf = b""
        while not self.done.is_set():
            try:
                chunk = self.sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if isinstance(msg, dict) and msg.get("event") == "log-message":
                    with LOCK:
                        self.lines.append("%s/%s: %s" % (msg.get("level"), msg.get("prefix"), str(msg.get("text", "")).rstrip()))

    def stop(self) -> list[str]:
        self.done.set()
        self.thread.join(2.0)
        try:
            self.sock.close()
        except OSError:
            pass
        with LOCK:
            return list(self.lines)


def code(reply: dict) -> str:
    return ((reply or {}).get("error") or {}).get("code") or ("ok" if (reply or {}).get("ok") else "none")


def first_state(reply: dict) -> str:
    return ((reply or {}).get("firstLoad") or {}).get("state", "none")


def environ_names(pid: int) -> set[str] | None:
    try:
        with open("/proc/%d/environ" % pid, "rb") as fh:
            return {item.split(b"=", 1)[0].decode("latin-1") for item in fh.read().split(b"\0") if item}
    except OSError:
        return None


def wait_until(predicate, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.1)
    return predicate()


# ------------------------------------------------------------------ the cases

def refused(rig: Rig, label: str, playlist: str, name: str, premise: tuple[str, str], sinks: list[tuple[str, str]],
            **start) -> None:
    """A start the relay must refuse: the first hop reached the provider
    (the premise, without which the sink being empty proves nothing), no
    sink was reached, and the start answered local_address."""
    since = mark()
    reply = rig.start(playlist, name, **start)
    server, prefix = premise
    rig.check("%s premise: the first hop reached %s" % (label, server), wait_until(lambda: hits(server, prefix, since), 3),
              "no %s request on %s" % (prefix, server))
    time.sleep(1.0)
    for sink, prefix in sinks:
        if sink in ("traps", "rtrap"):
            got = accepts(sink) - rig.accepts_before.get(sink, 0)
            rig.accepts_before[sink] = accepts(sink)
            rig.check("%s: %s accepted no connection" % (label, sink), got == 0, "%d accepted" % got)
        else:
            got = hits(sink, prefix, since)
            rig.check("%s: %s logged nothing under %s" % (label, sink, prefix or "/"), not got,
                      "%d request(s): %s" % (len(got), ", ".join(e["method"] + " " + e["path"] for e in got[:3])))
    rig.check("%s: the start answered local_address" % label, code(reply) == "local_address", "got %s" % code(reply))


def played(rig: Rig, label: str, playlist: str, name: str, server: str, prefix: str, least: int = 2, **start) -> dict:
    since = mark()
    reply = rig.start(playlist, name, **start)
    rig.check("%s: the start's first load is playing" % label, first_state(reply) == "playing",
              "got %s/%s" % (code(reply), first_state(reply)))
    rig.check("%s: time-pos moves" % label, rig.playing())
    got = wait_until(lambda: len(hits(server, prefix, since)) >= least, 6)
    rig.check("%s: %s served at least %d requests under %s" % (label, server, least, prefix), got,
              "%d" % len(hits(server, prefix, since)))
    return reply


def main() -> int:
    global WWW
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--runtime", required=True)
    ap.add_argument("--outer-netns", default="")
    ap.add_argument("--only", default="", choices=("", "R26", "R27", "R28", "R29", "R30", "R31", "R32"))
    opts = ap.parse_args()
    no_core()
    # A TERM (the scenario's bound) unwinds through main's `finally`, which
    # stops every player this run started; Python's default would not.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    for tool in ("mpv", "ffmpeg", "ffprobe", "openssl", "ip"):
        if shutil.which(tool) is None:
            print("SKIP relay-scenario: %s is not on PATH" % tool)
            return SKIP
    why = netns_up(opts.outer_netns)
    if why:
        print("SKIP relay-scenario: %s" % why)
        return SKIP
    tree = os.path.realpath(opts.tree)
    if not os.path.isfile(os.path.join(tree, "bin", "omarchy-iptv")):
        print("REFUSING: %s holds no bin/omarchy-iptv" % tree)
        return 2
    sock = os.path.join(opts.runtime, "omarchy-iptv", "mpv.sock")
    if len(os.fsencode(sock + ".relay")) > 107:
        print("REFUSING: the scratch socket path is %d bytes with its relay suffix, over sun_path's 107;"
              " set TMPDIR somewhere shorter" % len(os.fsencode(sock + ".relay")))
        return 2
    WWW = os.path.join(opts.work, "www")
    os.makedirs(WWW, mode=0o700)
    names = make_media(opts.work)
    playlists = routes(names)
    start_servers(opts.work, names)
    rig = Rig(tree, opts.work, opts.runtime)
    rig.accepts_before = {}
    try:
        if opts.only == "R27":
            rig.parse("pub")
            r27(rig)
        elif opts.only == "R26":
            rig.parse("pub")
            r26(rig)
        elif opts.only == "R28":
            r28(rig)
        elif opts.only == "R29":
            r29(rig)
        elif opts.only == "R30":
            r30(rig)
        elif opts.only == "R31":
            rig.parse("pub")
            r31(rig)
        elif opts.only == "R32":
            rig.parse("pub")
            r32(rig)
        else:
            cases(rig, playlists)
    finally:
        rig.stop()
        left = rig.reap()
        rig.check("teardown: every mpv and relay this run started is gone after `player stop`", not left,
                  "SIGKILLed through a checked pidfd: %s" % left)
        rig.check("teardown: the scratch socket and its relay socket are gone",
                  not os.path.lexists(rig.sock) and not os.path.lexists(rig.sock + ".relay"))
    print("== relay rig: %d passed, %d failed; %d mpv and %d relay process(es) started"
          % (rig.passed, rig.failed, sum(1 for w in rig.seen.values() if w == "mpv"),
             sum(1 for w in rig.seen.values() if w == "relay")))
    return 0 if rig.failed == 0 else 1


def cases(rig: Rig, playlists: dict) -> None:
    # R20 first: the parse.
    rig.parse("pub")
    rig.parse("lpl")
    rig.parse("lan")
    ids = rig.ids["pub"]
    rig.check("setup: the public playlist parsed (%d channels)" % len(ids), len(ids) >= 20, "%d" % len(ids))
    rig.check("setup: the loopback and LAN playlists parsed",
              len(rig.ids["lpl"]) == 2 and len(rig.ids["lan"]) == 1, "%r %r" % (rig.ids["lpl"], rig.ids["lan"]))
    rig.check("R20: an mmsh channel in a public playlist is skipped at the parse", "R20 mmsh" not in ids)

    # The controls first: without them every empty sink below proves nothing.
    played(rig, "R9a same-host 302", "pub", "C1 same-host 302", "pub", "/c1/", least=2)
    refused(rig, "R1 302 to 127.0.0.1", "pub", "R1 302 to this machine", ("pub", "/r1/"), [("trap", "/r1/")])
    played(rig, "R9e https same-host 302", "pub", "C9E https same-host 302", "pubs", "/c9e/", least=2)
    refused(rig, "R2 https 302 to 127.0.0.1", "pub", "R2 https 302 to this machine", ("pubs", "/r2/"), [("traps", "")])
    refused(rig, "R3 HLS variant on 127.0.0.1", "pub", "R3 HLS variant on this machine", ("pub", "/r3/"), [("trap", "/r3/")])
    refused(rig, "R4 HLS segments on 10.0.0.1", "pub", "R4 HLS segments on the LAN", ("pub", "/r4/"), [("lan", "/r4/")])
    refused(rig, "R5 HLS key on 127.0.0.1", "pub", "R5 HLS key on this machine", ("pub", "/r5/"), [("trap", "/r5/")])
    refused(rig, "R6a HLS init section on 127.0.0.1", "pub", "R6A HLS init section on this machine", ("pub", "/r6a/"),
            [("trap", "/r6a/")])
    since = mark()
    reply = rig.start("pub", "R6B HLS subtitles on this machine")
    rig.check("R6b premise: the master reached pub", bool(hits("pub", "/r6b/", since)))
    rig.check("R6b: the channel still plays without its subtitle", first_state(reply) == "playing" and rig.playing(),
              "got %s/%s" % (code(reply), first_state(reply)))
    rig.check("R6b: trap logged nothing under /r6b/", not hits("trap", "/r6b/", since),
              "%d request(s)" % len(hits("trap", "/r6b/", since)))
    refused(rig, "R7 DASH BaseURL on 127.0.0.1", "pub", "R7 DASH BaseURL on this machine", ("pub", "/r7/"), [("trap", "/r7/")])
    refused(rig, "R8 HLS variant 302 to 10.0.0.1", "pub", "R8 HLS variant 302 to the LAN", ("pub", "/r8/v302"),
            [("lan", "/r8/")])
    played(rig, "R9b HLS with its key", "pub", "C9B HLS with its key", "pub", "/m/enc/", least=2)
    rig.check("R9b: its key was fetched from pub", bool(hits("pub", "/c9b/key.bin")))
    played(rig, "R9c fMP4 HLS with WebVTT", "pub", "C9C fMP4 HLS with WebVTT", "pub", "/m/fmp4/", least=2)
    rig.check("R9c: its WebVTT rendition was fetched from pub", bool(hits("pub", "/c9c/sub0.vtt")))
    played(rig, "R9d DASH", "pub", "C9D DASH", "pub", "/m/dash/", least=2)

    # R13: the loopback relay source.
    refused(rig, "R13a loopback source, 302 to another port here", "lpl", "R13A 302 to another port here",
            ("lpl", "/r13a/"), [("trap", "/r13a/")])
    played(rig, "R13b loopback source, 302 to the LAN", "lpl", "R13B 302 to the LAN", "lan", "/r13b/", least=1)

    # R14: rtsp.
    rig.accepts_before["rtrap"] = accepts("rtrap")
    since = mark()
    reply = rig.start("pub", "R14 rtsp 302 to this machine")
    rig.check("R14 premise: the rtsp DESCRIBE reached the provider", bool(hits("rtsp", "/r14/redir", since)))
    time.sleep(1.0)
    rig.check("R14: rtrap accepted no connection", accepts("rtrap") == rig.accepts_before["rtrap"],
              "%d accepted" % (accepts("rtrap") - rig.accepts_before["rtrap"]))
    since = mark()
    reply = rig.start("pub", "C14 rtsp control")
    setups = [e for e in hits("rtsp", "", since) if e["method"] == "SETUP"]
    rig.check("R14 control: its SETUP asked for TCP interleaved over the user's --rtsp-transport=udp",
              bool(setups) and all("interleaved" in e.get("transport", "") for e in setups),
              "transports %r" % [e.get("transport", "") for e in setups])
    rig.check("R14 control: it plays", first_state(reply) == "playing" and rig.playing(),
              "got %s/%s" % (code(reply), first_state(reply)))
    # R17: keep-alive through the relay.
    _, status = rig.relay_status()
    up_before = (status or {}).get("upstream", -1)
    acc_before = accepts("ka")
    since = mark()
    played(rig, "R17 keep-alive HLS", "pub", "R17 keep-alive HLS", "ka", "/m/ts/", least=3)
    wait_until(lambda: len(hits("ka", "", since)) >= 5, 6)
    _, status = rig.relay_status()
    up = (status or {}).get("upstream", -1) - up_before if status and up_before >= 0 else -1
    got_acc, got_req = accepts("ka") - acc_before, len(hits("ka", "", since))
    # D-PLY-106 (2026-12-08): whether the PLAYER reuses a connection is the
    # player's own choice. mpv 0.41.0 over FFmpeg n9.0.2 did (7 requests over
    # 1 connection); mpv 0.42.0 over FFmpeg n9.1 with its libcurl backend off
    # (D-SINK-120) opens one connection for each request (7 over 7, measured),
    # and with the backend on reuses again (7 over 1). So this holds only
    # what the relay owes either player, no connection without a request,
    # and says which it met; the relay's own reuse of a kept-alive
    # connection is held in tests/test_relay.py (KeepAliveTest).
    rig.check("R17: ka served at least one request for each connection it accepted (%d over %d)" % (got_req, got_acc),
              0 < got_acc <= got_req)
    print("NOTE R17: this player %s (%d requests over %d connections)"
          % ("reused a connection" if got_acc < got_req else "opened a connection for each request", got_req, got_acc),
          flush=True)
    rig.check("R17: every connection ka accepted is one the relay made (relay upstream +%d)" % up, up == got_acc,
              "relay upstream +%d, ka accepted %d" % (up, got_acc))

    # R15: rtmps through the relay. FFmpeg's rtmps hands its options to tls,
    # which tunnels through the per-file http-proxy with a CONNECT before any
    # TLS or RTMP byte (measured by the design's rig, QA-RESULTS "D-SINK-102"); the relay judges
    # 11.0.0.1 and connects. The token is read off the player while the
    # load still waits in its handshake (the server answers nothing), and
    # the relay is asked that token's counts: every connection the server
    # accepted must be one the relay made for it. An FFmpeg that stopped
    # handing the option to rtmps's tls would connect directly, and the
    # relay would count none.
    acc_before = accepts("rtmps")
    reply = rig.start("pub", "R15 rtmps")
    token, _ = rig.token()
    counts = rig.relay_count(token) if token else None
    got_acc = accepts("rtmps") - acc_before
    up = (counts or {}).get("upstream", -1)
    rig.check("R15 premise: the rtmps channel's connection reached its server (%d accepted; start %s/%s)"
              % (got_acc, code(reply), first_state(reply)), got_acc >= 1)
    rig.check("R15: the rtmps load's token is on the player's per-file http-proxy", bool(token))
    rig.check("R15: the relay made an upstream connection for that load's token (+%d)" % up, up >= 1)
    rig.check("R15: every connection the rtmps server accepted is one the relay made for that token,"
              " so nothing connected directly", up == got_acc, "relay upstream %d, rtmps accepted %d" % (up, got_acc))
    rig.stop()

    # R19: a zap from a public channel to a local playlist's channel.
    played(rig, "R19 public live channel", "pub", "LIVE public", "pub", "/m/ts/", least=1)
    old, port = rig.token()
    rig.check("R19: the public load's token is on the player's per-file http-proxy", bool(old))
    since = mark()
    reply = rig.zap("lan", "R19 LAN live")
    rig.check("R19: the zap to the LAN playlist's channel was applied", (reply or {}).get("ok") is True and rig.playing(),
              "got %s" % code(reply))
    new, port2 = rig.token()
    rig.check("R19: the new load has a token of its own", bool(new) and new != old and port2 == port)
    t = mark()
    rig.check("R19: the old token still reaches a public target (it is live)",
              bool(old) and rig.via_relay(port, old, PUB + "/r19/late") == 200)
    rig.check("R19: the old token is still judged by the public rule: 10.0.0.1 refused 403",
              bool(old) and rig.via_relay(port, old, LAN + "/r19/late") == 403)
    rig.check("R19: and lan logged nothing for it", not [e for e in hits("lan", "/r19/late", t)])
    t2 = mark()
    rig.check("R19: the new token is judged by the local rule: 10.0.0.1 served",
              bool(new) and rig.via_relay(port, new, LAN + "/r19/late") == 200 and bool(hits("lan", "/r19/late", t2)))

    # R16: the relay SIGKILLed during play.
    rig.note_players()
    relay_pid, status = rig.relay_status()
    mpv_pid = (status or {}).get("child", 0)
    # The relay's pid is the control socket's peer, never another process's
    # parent; it is signalled only through a pidfd opened while its command
    # line reads as this tree's relay of THIS player.
    rfd = (rig.pidfd(relay_pid, "relay") if relay_pid > 1 and rig.seen.get(relay_pid) == "relay"
           and rig.relay_child(relay_pid) == mpv_pid else None)
    mfd = rig.pidfd(mpv_pid, "mpv") if mpv_pid > 1 else None
    rig.check("R16 premise: the relay answers, and its pid and its player's read as this run's",
              rfd is not None and mfd is not None, "relay %d player %d" % (relay_pid, mpv_pid))
    if rfd is not None and mfd is not None:
        signal.pidfd_send_signal(rfd, signal.SIGKILL)
        killed = mark()
        gone = bool(select.select([mfd], [], [], 2.0)[0])
        rig.check("R16: the player is gone within 2 s of its relay's SIGKILL", gone)
        time.sleep(3.0)
        late = [e for e in LOG if e["t"] > killed + 0.3]
        rig.check("R16: no server logged a request after it", not late,
                  "%d: %s" % (len(late), ", ".join(e["server"] + " " + e["path"] for e in late[:3])))
    for fd in (rfd, mfd):
        if fd is not None:
            os.close(fd)
    rig.settle_gone(3.0)

    # R18: a loadfile from another IPC client, with no token.
    played(rig, "R18 public live channel", "pub", "LIVE public", "pub", "/m/ts/", least=1)
    since = mark()
    ok, _ = rig.ipc("loadfile", PUB + "/r18/other.ts", "replace")
    rig.check("R18 premise: the player took the other client's loadfile", ok)
    time.sleep(4.0)
    rig.check("R18: pub logged nothing for the entry nobody here loaded", not hits("pub", "/r18/", since),
              "%d request(s)" % len(hits("pub", "/r18/", since)))
    rig.stop()

    # R21 (D-PLY-66): a ZAP the relay refuses, and the question the shell asks
    # once the failed open has ended the player. The shell's side of it is
    # the node suite's; here the shipping helper and the real relay answer it
    # in the window the real relay leaves (RELAY_LINGER_S after its player).
    for label, name, want in (("R21 a zap redirected to 127.0.0.1", "R21 302 to this machine", True),
                              ("R21c a zap to a 404, the control", "R21 gone", False)):
        played(rig, label + ": a public live channel first", "pub", "LIVE public", "pub", "/m/ts/", least=1)
        rig.note_players()
        relay_pid, status = rig.relay_status()
        mpv_pid = (status or {}).get("child", 0)
        mfd = rig.pidfd(mpv_pid, "mpv") if mpv_pid > 1 else None
        since = mark()
        reply = rig.zap("pub", name, session=True)
        handle = (reply or {}).get("relay")
        handle = handle if isinstance(handle, dict) else {}
        rig.check("%s: the zap was applied and its reply names the relay's pid and a load number" % label,
                  (reply or {}).get("ok") is True and relay_pid > 1 and handle.get("pid") == relay_pid
                  and isinstance(handle.get("load"), int) and handle.get("load", 0) >= 2,
                  "got %s, relay %r, the relay's pid %d" % (code(reply), handle, relay_pid))
        gone = mfd is not None and bool(select.select([mfd], [], [], 10.0)[0])
        died = time.monotonic()
        rig.check("%s premise: the failed open ended the player" % label, gone)
        ask = ["player", "refused", "--socket", rig.sock, "--relay-pid", str(handle.get("pid", 0)),
               "--load", str(handle.get("load", 0))]
        rc, answer, _ = rig.helper_run(ask)
        took = time.monotonic() - died
        count = (answer or {}).get("refused")
        if want:
            rig.check("%s: asked once the player had gone, the relay answers that it refused the load" % label,
                      rc == 0 and isinstance(count, int) and not isinstance(count, bool) and count >= 1,
                      "exit %d, %r, %.2f s after the player's death" % (rc, answer, took))
            rig.check("%s: trap logged nothing under /r21/" % label, not hits("trap", "/r21/", since),
                      "%d request(s)" % len(hits("trap", "/r21/", since)))
        else:
            rig.check("%s: asked once the player had gone, the relay answers that it refused nothing" % label,
                      rc == 0 and count == 0 and not isinstance(count, bool),
                      "exit %d, %r, %.2f s after the player's death" % (rc, answer, took))
        print("NOTE %s: the answer came %.2f s after the player's death" % (label, took), flush=True)
        if mfd is not None:
            os.close(mfd)
        rig.settle_gone(5.0)
        rc, late, _ = rig.helper_run(ask)
        rig.check("%s: once the relay has gone too, the question answers null and is no error" % label,
                  rc == 0 and late == {"ok": True, "kind": "player.refused", "refused": None}, "exit %d, %r" % (rc, late))

    # R10: the session's proxy variables.
    proxy_env = {"http_proxy": UPROXY, "no_proxy": "*"}
    up_before = len(hits("uproxy"))
    refused(rig, "R10 no_proxy=* and http_proxy in the session", "pub", "R10 302 to this machine", ("pub", "/r10/"),
            [("trap", "/r10/")], extra_env=proxy_env)
    mpvs = [pid for pid, what in rig.seen.items() if what == "mpv" and rig.ours(pid) == "mpv"]
    if not mpvs:
        rig.start("pub", "LIVE public", extra_env=proxy_env)
        mpvs = [pid for pid, what in rig.seen.items() if what == "mpv" and rig.ours(pid) == "mpv"]
    names = environ_names(mpvs[0]) if mpvs else None
    rig.check("R10: the player's environment holds no lowercase http_proxy or no_proxy",
              names is not None and not {"http_proxy", "no_proxy"} & names,
              "player %s, names %s" % (mpvs[:1], sorted({"http_proxy", "no_proxy"} & (names or set()))))
    rig.check("R10: uproxy logged nothing", len(hits("uproxy")) == up_before, "%d" % (len(hits("uproxy")) - up_before))
    rig.stop()

    # R11: the user's mpv.conf.
    conf = os.path.join(rig.home, ".config", "mpv", "mpv.conf")
    with open(conf, "w") as fh:
        fh.write("http-proxy=%s\ndemuxer-lavf-o=http_proxy=%s\n[protocol.http]\nhttp-proxy=%s\n"
                 "stream-lavf-o=http_proxy=%s\n" % (UPROXY, UPROXY, UPROXY, UPROXY))
    try:
        up_before = len(hits("uproxy"))
        refused(rig, "R11a mpv.conf proxies, 302 to 127.0.0.1", "pub", "R11A 302 to this machine", ("pub", "/r11a/"),
                [("trap", "/r11a/")])
        refused(rig, "R11b mpv.conf proxies, HLS variant on 127.0.0.1", "pub", "R11B HLS variant on this machine",
                ("pub", "/r11b/"), [("trap", "/r11b/")])
        played(rig, "R11c mpv.conf proxies, HLS control", "pub", "C11 HLS control", "pub", "/m/ts/", least=2)
        rig.check("R11: uproxy logged nothing", len(hits("uproxy")) == up_before, "%d" % (len(hits("uproxy")) - up_before))
        rig.stop()
    finally:
        os.unlink(conf)

    # R12: --http-proxy as a token.
    up_before = len(hits("uproxy"))
    reply = played(rig, "R12 --http-proxy token, HLS control", "pub", "C11 HLS control", "pub", "/m/ts/", least=2,
                   mpv_extra=("--http-proxy=" + UPROXY,))
    rig.check("R12: the start's reply says the token was dropped",
              "dropped mpvArg --http-proxy" in (reply or {}).get("warnings", []), "warnings %r" % (reply or {}).get("warnings"))
    _, status = rig.relay_status()
    rig.check("R12: the control went through the relay", (status or {}).get("upstream", 0) > 0)
    rig.check("R12: uproxy logged nothing", len(hits("uproxy")) == up_before, "%d" % (len(hits("uproxy")) - up_before))
    rig.stop()

    # R22 (D-SINK-121): FFmpeg n9.1's own `libcurl` protocol, chosen for an
    # http(s) open by the URLContext option `prefer_libcurl`, which aviobuf.c
    # carries into nested opens. In the demuxer map it would reach every HLS
    # playlist, segment and key open; that FFmpeg then refuses `libcurl`
    # against the pinned protocol list was READ in avio.c and never run. The
    # player starts on a direct stream (no nested open, so it plays either
    # way), its map is read, mpv's log is tapped, and it is zapped to an
    # all-public HLS channel whose segments are nested opens.
    conf = os.path.join(rig.home, ".config", "mpv", "mpv.conf")
    # [Round 2: FFmpeg reads the key ignoring ASCII case (av_dict_get), so the
    # upper- and mixed-case arms; the recheck measured PREFER_LIBCURL kept.]
    for label, conf_text, extra in (("R22 mpv.conf", "demuxer-lavf-o=prefer_libcurl=1\n", ()),
                                    ("R22 token", "", ("--demuxer-lavf-o-append=prefer_libcurl=1",)),
                                    ("R22 upper-case mpv.conf", "demuxer-lavf-o=PREFER_LIBCURL=1\n", ()),
                                    ("R22 upper-case token", "", ("--demuxer-lavf-o-append=PREFER_LIBCURL=1",)),
                                    ("R22 mixed-case token", "", ("--demuxer-lavf-o-append=Prefer_LibCurl=1",))):
        if conf_text:
            with open(conf, "w") as fh:
                fh.write(conf_text)
        try:
            r22(rig, label, extra)
        finally:
            rig.stop()
            if conf_text:
                os.unlink(conf)

    # R23 (D-SINK-122): an upper-case HTTP_PROXY in the demuxer map.
    for label, conf_text, extra, shadows in (
            ("R23 control, no key", "", (), ()),
            ("R23 upper-case token", "", ("--demuxer-lavf-o-append=HTTP_PROXY=" + UPROXY,), ()),
            ("R23 upper-case mpv.conf", "demuxer-lavf-o=HTTP_PROXY=%s\n" % UPROXY, (), ()),
            ("R23 another client's case shadows", "", (),
             ("HTTP_PROXY=" + UPROXY, "PROTOCOL_WHITELIST", "FORMAT_WHITELIST", "TLS_VERIFY"))):
        if conf_text:
            with open(conf, "w") as fh:
                fh.write(conf_text)
        try:
            r23(rig, label, extra, shadows)
        finally:
            rig.stop()
            if conf_text:
                os.unlink(conf)

    # R24 and R25 (F-GATE-37): http's method and mov's references.
    f_gate_37_cases(rig)


def f_gate_37_cases(rig: Rig) -> None:
    """R24 and R25 (F-GATE-37's findings, D-SINK-124 and D-SINK-125), and
    R26 (its round 3: rtsp_flags' listen bit, observed)."""
    conf = os.path.join(rig.home, ".config", "mpv", "mpv.conf")
    injected = "GET %s/r24/leak HTTP/1.1\r\nX-R24:" % KA
    for label, conf_text, runtime in (("R24 another client's CR LF method", "", {"method": injected}),
                                      ("R24 mpv.conf method=POST", "demuxer-lavf-o=method=POST\n", {})):
        if conf_text:
            with open(conf, "w") as fh:
                fh.write(conf_text)
        try:
            r24(rig, label, runtime)
        finally:
            rig.stop()
            if conf_text:
                os.unlink(conf)
    for label, conf_text, extra, channel, sink in (
            ("R25 token, relative reference", "", ("--demuxer-lavf-o-append=enable_drefs=1",),
             "R25 mov with a relative reference", ("pub", "/r25/x.mov")),
            ("R25 mpv.conf, host reference", "demuxer-lavf-o=enable_drefs=1,use_absolute_path=1\n", (),
             "R25 mov with a host reference", ("trap80", ""))):
        if conf_text:
            with open(conf, "w") as fh:
                fh.write(conf_text)
        try:
            r25(rig, label, extra, channel, sink)
        finally:
            rig.stop()
            if conf_text:
                os.unlink(conf)
    # R26 (round 3, G10): what rtsp_flags' allowed class rests on, observed.
    r26(rig)
    # R27 (D-HOST-23): an rtp channel plays again, observed at the sink.
    r27(rig)
    # R28 (D-HOST-24, J25): the probe while a local playlist's rtsp
    # channel plays. After R27, whose capture must see no TCP frame.
    r28(rig)
    # R29 (D-SINK-126, J32): a loopback playlist's srt channel on its own
    # port number, observed at a UDP socket there.
    r29(rig)
    # R30 (D-SINK-127, J113): the receive buffer a udp channel's address
    # asks for, observed in the player's own mappings.
    r30(rig)
    # R31 (O8, the owner's decision of 2026-12-28): a stream-record line in
    # the user's own mpv.conf saves nothing in the plugin's player.
    r31(rig)
    # R32 (J1137, extending O8): mpv's disk cache file does not outlive
    # its file in the plugin's player.
    r32(rig)


class Account:
    """The relay's upstream count beside pub's accepts, read together every
    0.1 s from construction until the relay stops answering or settle() is
    called (R22 and R23): the relay lingers only RELAY_LINGER_S after a
    player that ended, so the last pair it answered is the one judged."""

    def __init__(self, rig: Rig) -> None:
        self.rig = rig
        _, status = rig.relay_status()
        self.up0, self.acc0 = (status or {}).get("upstream", -1), accepts("pub")
        self.pairs: list[tuple[int, int]] = []
        self.done = threading.Event()
        self.thread = threading.Thread(target=self.poll, daemon=True)
        self.thread.start()

    def poll(self) -> None:
        while not self.done.is_set():
            _, st = self.rig.relay_status()
            if st is None:
                return
            with LOCK:
                self.pairs.append((st.get("upstream", -1), ACCEPTS["pub"]))
            self.done.wait(0.1)

    def settle(self) -> tuple[int, int]:
        """Until the traffic has stopped (the VOD's six segments fetched, or
        the open refused): the last pair unchanged for 1.5 s, or 12 s. ->
        (relay upstream since construction, pub accepted since construction),
        upstream -1 when the relay never answered. pub's accepts are read
        again at the end: a connection made after the relay's last answer
        cannot have been the relay's."""
        deadline = mark() + 12
        while mark() < deadline and self.thread.is_alive():
            with LOCK:
                tail = self.pairs[-16:]
            if len(tail) >= 16 and len(set(tail)) == 1:
                break
            time.sleep(0.2)
        self.done.set()
        self.thread.join(3.0)
        with LOCK:
            up1 = self.pairs[-1][0] if self.pairs else -1
        return (up1 - self.up0 if self.up0 >= 0 and up1 >= 0 else -1), accepts("pub") - self.acc0


def r23(rig: Rig, label: str, extra: tuple, shadows: tuple) -> None:
    """D-SINK-122. On a tree without the fold, the token is kept, the map
    holds HTTP_PROXY after the start's read-back, and trap logs R3's variant:
    the HLS demuxer's own opens went out with no proxy at all."""
    up_before = len(hits("uproxy"))
    reply = rig.start("pub", "C1 same-host 302", mpv_extra=extra)
    rig.check("%s premise: the start on a direct stream plays" % label,
              first_state(reply) == "playing" and rig.playing(), "got %s/%s" % (code(reply), first_state(reply)))
    if extra:
        rig.check("%s: the start's reply says the token was dropped" % label,
                  "dropped mpvArg --demuxer-lavf-o-append" in (reply or {}).get("warnings", []),
                  "warnings %r" % (reply or {}).get("warnings"))
    if shadows:
        # A shadow named without a value carries the value the pin holds
        # under the lower-case key, so the map's pinned VALUES are all
        # unchanged and only a key's spelling differs.
        _, pinned = rig.ipc("get_property", "demuxer-lavf-o")
        pinned = pinned if isinstance(pinned, dict) else {}
        items = [item if "=" in item else "%s=%s" % (item, pinned.get(fold(item), "")) for item in shadows]
        took = [rig.ipc("change-list", "demuxer-lavf-o", "append", item)[0] for item in items]
        ok, demuxer = rig.ipc("get_property", "demuxer-lavf-o")
        held = sorted(k for k in demuxer if k != fold(k)) if ok and isinstance(demuxer, dict) else []
        rig.check("%s premise: another IPC client's appends were taken, and the map holds them beside the pins"
                  % label, all(took) and len(held) == len(shadows), "took %r, shadows held %r" % (took, held))
        # The read-back runs at the next zap: to an all-public HLS channel,
        # whose every connection must then be the relay's.
        account = Account(rig)
        since = mark()
        zapped = rig.zap("pub", "C11 HLS control")
        plays = (zapped or {}).get("ok") is True and rig.playing()
        up, acc = account.settle()
        rig.check("%s: the zap to an all-public HLS channel was applied and time-pos moves" % label, plays,
                  "got %s" % code(zapped))
        rig.check("%s: every connection pub accepted since that zap is one the relay made"
                  " (relay upstream +%d, pub accepted +%d)" % (label, up, acc), up >= 0 and up == acc)
        rig.check("%s: pub served at least 2 segment requests under /m/ts/" % label,
                  len(hits("pub", "/m/ts/", since)) >= 2, "%d" % len(hits("pub", "/m/ts/", since)))
    ok, demuxer = rig.ipc("get_property", "demuxer-lavf-o")
    rig.check("%s premise: the player's demuxer-lavf-o reads as a map" % label, ok and isinstance(demuxer, dict))
    proxies = [k for k in demuxer if fold(k) == "http_proxy"] if isinstance(demuxer, dict) else []
    rig.check("%s: the map holds no key whose ASCII-folded form is http_proxy once a read-back has run" % label,
              not proxies, "it holds %r" % proxies)
    if shadows:
        held = [k for k in demuxer if k != fold(k)] if isinstance(demuxer, dict) else []
        rig.check("%s: the map holds no case shadow of a pinned key once the zap's read-back has run" % label,
                  not held, "it holds %r" % held)
    since = mark()
    rig.zap("pub", "R3 HLS variant on this machine")
    rig.check("%s premise: the zap's master reached pub" % label, wait_until(lambda: hits("pub", "/r3/", since), 3),
              "no /r3/ request on pub")
    reached = wait_until(lambda: hits("trap", "/r3/", since), 4)
    got = hits("trap", "/r3/", since)
    rig.check("%s: trap logged nothing under /r3/" % label, not reached and not got,
              "%d request(s): %s" % (len(got), ", ".join(e["method"] + " " + e["path"] for e in got[:3])))
    rig.check("%s: uproxy logged nothing" % label, len(hits("uproxy")) == up_before,
              "%d" % (len(hits("uproxy")) - up_before))
    print("NOTE %s: pub logged %s since the R3 zap" % (label, ", ".join(e["method"] + " " + e["path"]
                                                                       for e in hits("pub", "/r3/", since)[:4])),
          flush=True)


def map_keys(rig: Rig, label: str, folded: tuple, when: str) -> None:
    ok, demuxer = rig.ipc("get_property", "demuxer-lavf-o")
    named = [k for k in demuxer if fold(k) in folded] if ok and isinstance(demuxer, dict) else []
    rig.check("%s: the map holds no key whose ASCII-folded form is %s once %s" % (label, " or ".join(folded), when),
              ok and isinstance(demuxer, dict) and not named,
              "it holds %r" % named if ok and isinstance(demuxer, dict) else "the map could not be read")


def r24(rig: Rig, label: str, runtime: dict) -> None:
    """D-SINK-124. On a tree without the fix, the map keeps `method`, and the
    HLS demuxer's nested requests carry it: the CR LF one names ka's /r24/
    as its target, POST is refused by the relay, and the channel does not
    play."""
    reply = rig.start("pub", "C1 same-host 302")
    rig.check("%s premise: the start on a direct stream plays" % label,
              first_state(reply) == "playing" and rig.playing(), "got %s/%s" % (code(reply), first_state(reply)))
    ok, demuxer = rig.ipc("get_property", "demuxer-lavf-o")
    if runtime:
        took = rig.ipc("set_property", "demuxer-lavf-o", dict(demuxer if isinstance(demuxer, dict) else {}, **runtime))[0]
        ok, demuxer = rig.ipc("get_property", "demuxer-lavf-o")
        rig.check("%s premise: another IPC client's write was taken, CR LF and all" % label,
                  took and isinstance(demuxer, dict) and "\r\n" in str(demuxer.get("method", "")))
    else:
        map_keys(rig, label, ("method",), "the start's read-back has run")
    account = Account(rig)
    since = mark()
    zapped = rig.zap("pub", "C11 HLS control")
    plays = (zapped or {}).get("ok") is True and rig.playing()
    up, acc = account.settle()
    rig.check("%s: the zap to an all-public HLS channel was applied and time-pos moves" % label, plays,
              "got %s" % code(zapped))
    rig.check("%s: pub served at least 2 segment requests under /m/ts/" % label,
              len(hits("pub", "/m/ts/", since)) >= 2, "%d" % len(hits("pub", "/m/ts/", since)))
    rig.check("%s: every connection pub accepted since the zap is one the relay made (relay upstream +%d, pub accepted +%d)"
              % (label, up, acc), up >= 0 and up == acc)
    got = hits("ka", "/r24/", since)
    rig.check("%s: ka logged nothing under /r24/" % label, not got,
              "%d request(s): %s" % (len(got), ", ".join(e["method"] + " " + e["path"] for e in got[:3])))
    map_keys(rig, label, ("method",), "the zap's read-back has run")


def r25(rig: Rig, label: str, extra: tuple, channel: str, sink: tuple) -> None:
    """D-SINK-125. On a tree without the fix, the token is kept (or the
    mpv.conf line stays in the map), and mov opens the alias with no
    options: pub's /r25/x.mov directly, past the relay, or 127.0.0.1:80."""
    reply = rig.start("pub", "C1 same-host 302", mpv_extra=extra)
    rig.check("%s premise: the start on a direct stream plays" % label,
              first_state(reply) == "playing" and rig.playing(), "got %s/%s" % (code(reply), first_state(reply)))
    if extra:
        rig.check("%s: the start's reply says the token was dropped" % label,
                  "dropped mpvArg --demuxer-lavf-o-append" in (reply or {}).get("warnings", []),
                  "warnings %r" % (reply or {}).get("warnings"))
    map_keys(rig, label, ("enable_drefs", "use_absolute_path"), "the start's read-back has run")
    account = Account(rig)
    since = mark()
    sink_accepts = accepts(sink[0])
    zapped = rig.zap("pub", channel)
    plays = (zapped or {}).get("ok") is True and rig.playing()
    up, acc = account.settle()
    rig.check("%s: the zap to the mov channel was applied and time-pos moves" % label, plays, "got %s" % code(zapped))
    path = "/r25/stream.mp4" if "relative" in channel else "/"
    served = [e for e in hits("pub", "", since) if e["path"] == path]
    rig.check("%s premise: pub served the channel's file" % label, bool(served), "no %s request on pub" % path)
    got = hits(sink[0], sink[1], since)
    # pub also serves the channel's own file, through the relay, so its
    # accepts are held by the relay count below; trap80 serves nothing.
    quiet = sink[0] == "pub" or accepts(sink[0]) == sink_accepts
    rig.check("%s: %s logged nothing under %s%s" % (label, sink[0], sink[1] or "/",
                                                     "" if sink[0] == "pub" else ", and accepted no connection"),
              not got and quiet,
              "%d request(s): %s; %d accepted" % (len(got), ", ".join(e["method"] + " " + e["path"] for e in got[:3]),
                                                  accepts(sink[0]) - sink_accepts))
    rig.check("%s: every connection pub accepted since the zap is one the relay made (relay upstream +%d, pub accepted +%d)"
              % (label, up, acc), up >= 0 and up == acc)
    print("NOTE %s: pub logged %s since the zap" % (label, ", ".join(e["method"] + " " + e["path"]
                                                                   for e in hits("pub", "", since)[:6])), flush=True)


def tcp_listeners(port: int) -> list[str] | None:
    """The local addresses of this network namespace's LISTEN sockets on
    `port`, read off /proc/net/tcp and tcp6 (state 0A), any address; None
    when the IPv4 table cannot be read, so a reading that could not be made
    is never read as nothing listening."""
    out = []
    want = "%04X" % port
    for table, needed in (("/proc/net/tcp", True), ("/proc/net/tcp6", False)):
        try:
            with open(table) as fh:
                rows = fh.read().splitlines()[1:]
        except OSError:
            if needed:
                return None
            continue
        for row in rows:
            cols = row.split()
            if len(cols) > 3 and cols[3] == "0A" and cols[1].rsplit(":", 1)[-1] == want:
                out.append(cols[1])
    return out


class ListenWatch:
    """R26's observer: every LISTEN socket on `port` in this namespace, read
    every 10 ms on a thread of this process from construction until stop(),
    which reads once more. A listener FFmpeg's rtsp opens stays until a peer
    connects or its timeout ends. MEASURED on n9.1 by round 3's recheck
    (ffprobe inside `unshare -rn`, /proc/net/tcp read about every 0.5 ms):
    the shortest listener FFmpeg made held LISTEN for 99 ms (tcp with
    `listen_timeout=1`, and the same with 30), and through rtsp
    `-listen_timeout 1` held 1.10 s, so about ten readings at the least. A
    listener shorter than one interval would be missed by this watch and
    caught only by the checks that ask for tcp's refusal line. `reads`
    counts the readings that could be made: a watch that read nothing saw
    nothing, and its check is red."""

    def __init__(self, port: int) -> None:
        self.port = port
        self.seen: list[str] = []
        self.reads = 0
        self.done = threading.Event()
        self.thread = threading.Thread(target=self.poll, daemon=True)
        self.thread.start()

    def read(self) -> None:
        rows = tcp_listeners(self.port)
        if rows is None:
            return
        with LOCK:
            self.reads += 1
            for row in rows:
                if row not in self.seen:
                    self.seen.append(row)

    def poll(self) -> None:
        while not self.done.is_set():
            self.read()
            self.done.wait(0.01)

    def stop(self) -> tuple[list[str], int]:
        self.done.set()
        self.thread.join(2.0)
        self.read()
        with LOCK:
            return list(self.seen), self.reads


def r26_ffprobe(rig: Rig, flags: list[str]) -> dict:
    """One ffprobe on rtsp://11.0.0.1:R26_PROBE_PORT, which nothing serves,
    under a ListenWatch on that port and a hard timeout. FFmpeg alone: no
    helper, no mpv, no pin."""
    url = "rtsp://%s:%d/r26/x" % (PUB_IP, R26_PROBE_PORT)
    watch = ListenWatch(R26_PROBE_PORT)
    began = mark()
    try:
        done = run(["ffprobe", "-hide_banner", "-loglevel", "error"] + flags + [url], timeout=20,
                   env=dict(os.environ, HOME=rig.work))
        rc, err = done.returncode, done.stderr or ""
    except subprocess.TimeoutExpired as exc:
        err = exc.stderr or ""
        rc, err = None, err.decode("utf-8", "replace") if isinstance(err, bytes) else err
    took = mark() - began
    seen, reads = watch.stop()
    return {"rc": rc, "err": err, "took": took, "seen": seen, "reads": reads}


def range_refusal(lines: list[str]) -> list[str]:
    """The lines that are tcp's refusal of the listen_timeout rtsp_listen
    asked for: they name the key, the -1000 and "out of range"."""
    return [line for line in lines if "listen_timeout" in line and "-1000" in line and "out of range" in line]


def r26(rig: Rig) -> None:
    """F-GATE-37 round 3 (G10). `rtsp_flags` is allowed in the demuxer map on
    two FFmpeg source behaviours no `-h` listing prints: rtsp_listen asks
    tcp for `?listen&listen_timeout=` 1000 times the demuxer's own
    listen_timeout (removed from the map, so its default, -1), and tcp_open
    returns the option parser's range error for that -1000. On an FFmpeg
    where either changed, an allowed key would make the player LISTEN: arm
    (i) is red on FFmpeg alone, arm (iii) on the whole chain, and arm (ii)
    shows the observer would have seen it."""
    # The observer first, on both ports: a listener this process opens is
    # read, and is gone once closed.
    for port in (R26_PROBE_PORT, R26_PLAYER_PORT):
        idle = tcp_listeners(port)
        watch = ListenWatch(port)
        with socket.socket() as lsock:
            lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            lsock.bind((PUB_IP, port))
            lsock.listen(1)
            wait_until(lambda: bool(watch.seen), 3)
        seen, reads = watch.stop()
        rig.check("R26 premise: nothing listens on %s:%d, and the observer reads a listener this rig opens there"
                  " and none once it is closed" % (PUB_IP, port),
                  idle == [] and len(seen) == 1 and reads >= 2 and tcp_listeners(port) == [],
                  "before %r, seen %r; %d readings made, after %r" % (idle, seen, reads, tcp_listeners(port)))

    # (i) FFmpeg alone.
    for flag in ("listen", "2"):
        label = "R26 ffprobe -rtsp_flags %s" % flag
        got = r26_ffprobe(rig, ["-rtsp_flags", flag])
        lines = got["err"].splitlines()
        rig.check("%s: it fails, naming a listen_timeout of -1000 out of range" % label,
                  got["rc"] not in (0, None) and bool(range_refusal(lines)),
                  "exit %r, stderr %r" % (got["rc"], got["err"].strip()[-300:]))
        rig.check("%s: it ends at once (%.2f s)" % (label, got["took"]), got["rc"] is not None and got["took"] < 5.0,
                  "exit %r after %.2f s" % (got["rc"], got["took"]))
        rig.check("%s: no LISTEN socket appeared on port %d while it ran" % (label, R26_PROBE_PORT),
                  got["seen"] == [] and got["reads"] >= 1,
                  "seen %r; %d readings made" % (got["seen"], got["reads"]))
        for line in range_refusal(lines)[:1]:
            print("NOTE %s: %s" % (label, re.sub(r" @ 0x[0-9a-f]+", "", line.strip())[:200]), flush=True)

    # (ii) The control: with a listen_timeout of its own the same open
    # LISTENS, and the observer sees it.
    label = "R26 control, ffprobe -rtsp_flags listen -listen_timeout 2"
    got = r26_ffprobe(rig, ["-rtsp_flags", "listen", "-listen_timeout", "2"])
    rig.check("%s: it listens on port %d, and the observer sees it" % (label, R26_PROBE_PORT),
              bool(got["seen"]) and not range_refusal(got["err"].splitlines()),
              "seen %r; %d readings made, exit %r, stderr %r"
              % (got["seen"], got["reads"], got["rc"], got["err"].strip()[-200:]))
    rig.check("%s: it ends by itself (%.2f s), and nothing listens there after" % (label, got["took"]),
              got["rc"] is not None and tcp_listeners(R26_PROBE_PORT) == [],
              "exit %r, listening after %r" % (got["rc"], tcp_listeners(R26_PROBE_PORT)))
    print("NOTE %s: listened on %s; exit %r, %s" % (label, ", ".join(got["seen"]) or "nothing", got["rc"],
                                                     re.sub(r" @ 0x[0-9a-f]+", "", got["err"].strip().replace("\n", " | "))[:200]),
          flush=True)

    # (iii) The whole chain: the helper's own start, pins and read-back.
    conf = os.path.join(rig.home, ".config", "mpv", "mpv.conf")
    # The third is the settle of round 3's recheck (G12): the same line
    # holding listen_timeout too, which the helper's read-back must remove.
    # With it left in, rtsp_listen asks tcp for 5000 and the player listens.
    for label, conf_text, extra, value, gone in (
            ("R26 token rtsp_flags=2", "", ("--demuxer-lavf-o=rtsp_flags=2",), "2", ""),
            ("R26 mpv.conf rtsp_flags=listen", "demuxer-lavf-o=rtsp_flags=listen\n", (), "listen", ""),
            ("R26 mpv.conf rtsp_flags=listen,listen_timeout=5",
             "demuxer-lavf-o=rtsp_flags=listen,listen_timeout=5\n", (), "listen", "listen_timeout")):
        if conf_text:
            with open(conf, "w") as fh:
                fh.write(conf_text)
        watch = ListenWatch(R26_PLAYER_PORT)
        try:
            r26_player(rig, label, extra, value, gone)
        finally:
            rig.stop()
            if conf_text:
                os.unlink(conf)
        seen, reads = watch.stop()
        rig.check("%s: no LISTEN socket appeared on port %d from before the start until after the stop"
                  % (label, R26_PLAYER_PORT), seen == [] and reads >= 1, "seen %r; %d readings made" % (seen, reads))


def r26_player(rig: Rig, label: str, extra: tuple, value: str, gone: str) -> None:
    """Arm (iii), under the caller's ListenWatch. First the start itself on
    the rtsp channel: its first load fails. A failed load ends this player
    (it is not started idle), so what the map held and why the load failed
    are read on a second player: started on a direct stream, its map read
    once the start's read-back has run, mpv's log tapped, and zapped to the
    same rtsp channel. Without that log the empty port alone would fail the
    load (connection refused), flag or no flag. That second player is kept
    past the failed load (Rig.keep_past_a_failed_load, F-HARNESS-156), and
    the wait is for the two lines the check counts, bounded: on a player
    that ends with the load the lines were missing whenever its shutdown
    came first (measured; that mpv never sent them is inferred), and no
    wait brings back a line that was never sent. `gone` names a key the
    caller's mpv.conf line also set and the read-back must have removed,
    asked by the key's ASCII fold, which is how FFmpeg's dictionary finds
    it; empty when the line set none."""
    reply = rig.start("pub", "R26 rtsp nobody serves", mpv_extra=extra)
    if extra:
        rig.check("%s: the filter kept the token (the start's reply drops no --demuxer-lavf-o token)" % label,
                  not [w for w in (reply or {}).get("warnings", []) if "--demuxer-lavf-o" in str(w)],
                  "warnings %r" % (reply or {}).get("warnings"))
    rig.check("%s: the start on the rtsp channel answers that its first load failed" % label,
              first_state(reply) == "failed", "got %s/%s" % (code(reply), first_state(reply)))
    rig.stop()
    reply = rig.start("pub", "C1 same-host 302", mpv_extra=extra)
    rig.check("%s premise: a start on a direct stream plays" % label,
              first_state(reply) == "playing" and rig.playing(), "got %s/%s" % (code(reply), first_state(reply)))
    ok, demuxer = rig.ipc("get_property", "demuxer-lavf-o")
    held = demuxer.get("rtsp_flags") if ok and isinstance(demuxer, dict) else None
    rig.check("%s premise: the map still holds rtsp_flags=%s once the start's read-back has run" % (label, value),
              held == value, "it holds %r" % (held if ok and isinstance(demuxer, dict) else "nothing readable"))
    if gone:
        named = [k for k in demuxer if fold(k) == gone] if ok and isinstance(demuxer, dict) else None
        rig.check("%s: the map holds no key whose ASCII-folded form is %s once the start's read-back has run"
                  % (label, gone), named == [], "it holds %r" % (named if named is not None else "nothing readable"))
    kept = rig.keep_past_a_failed_load()
    tap = LogTap(rig.sock)
    rig.check("%s premise: mpv's log is tapped over its IPC, on a player this rig keeps past a failed load"
              " (idle=yes reads back)" % label, tap.ok and kept, "tapped %s, kept %s" % (tap.ok, kept))
    zapped = rig.zap("pub", "R26 rtsp nobody serves")

    def told() -> bool:
        with LOCK:
            return bool(range_refusal(tap.lines)) and any("Unable to open RTSP for listening" in line
                                                          for line in tap.lines)
    # For both lines the check counts, or until the player is gone (it
    # should not go: a player that left anyway is read as it is, and its
    # tap to the end of what mpv sent).
    wait_until(lambda: told() or not rig.alive(), 10)
    time.sleep(0.5)
    lines = tap.stop()
    refusal = range_refusal(lines)
    listen_path = [line for line in lines if "Unable to open RTSP for listening" in line]
    connects = [line for line in lines if "Connection refused" in line]
    rig.check("%s: the zap to the rtsp channel was applied, and its load ends in the rtsp demuxer's listen path at"
              " tcp's range refusal of listen_timeout=-1000 (no connection was tried)" % label,
              (zapped or {}).get("ok") is True and bool(refusal) and bool(listen_path) and not connects,
              "zap %s; %d refusal line(s), %d listen-path line(s), %d connection-refused line(s) of %d logged"
              % (code(zapped), len(refusal), len(listen_path), len(connects), len(lines)))
    for line in (refusal[:1] + listen_path[:1]):
        print("NOTE %s log: %s" % (label, line[:240]), flush=True)


# ------------------------------------------------------------------ R27

def proc_addr(text: str) -> str:
    """A local or remote address of a /proc/net socket table row, as
    `address:port`: the kernel prints each 32-bit word of the address in
    host order (`0100007F:1F90` is 127.0.0.1:8080 here)."""
    addr, _, port = text.rpartition(":")
    try:
        raw = b"".join(bytes.fromhex(addr[i:i + 8])[::-1] for i in range(0, len(addr), 8))
        host = socket.inet_ntop(socket.AF_INET if len(raw) == 4 else socket.AF_INET6, raw)
        return "%s:%d" % (host, int(port, 16))
    except (ValueError, OSError):
        return text


INET_TABLES = (("udp", True), ("tcp", True), ("raw", False), ("udp6", False), ("tcp6", False), ("raw6", False))


def inet_rows() -> list[tuple[str, str, str]] | None:
    """Every socket of this network namespace's UDP, TCP and raw tables,
    IPv4 and IPv6: (table, local address:port, inode). None when the udp or
    tcp table cannot be read, so a reading that could not be made is never
    read as no socket."""
    out = []
    for table, needed in INET_TABLES:
        try:
            with open("/proc/net/" + table) as fh:
                rows = fh.read().splitlines()[1:]
        except OSError:
            if needed:
                return None
            continue
        for row in rows:
            cols = row.split()
            if len(cols) > 9:
                out.append((table, proc_addr(cols[1]), cols[9]))
    return out


def socket_inodes(pid: int) -> set[str]:
    """The inode of every socket among `pid`'s open descriptors."""
    out = set()
    try:
        names = os.listdir("/proc/%d/fd" % pid)
    except OSError:
        return out
    for name in names:
        try:
            link = os.readlink("/proc/%d/fd/%s" % (pid, name))
        except OSError:
            continue
        if link.startswith("socket:["):
            out.add(link[8:-1])
    return out


def inet_sockets(pids: list[int]) -> frozenset | None:
    """The inet sockets the processes `pids` hold now, as (table, local
    address:port): the socket tables joined to the processes' own
    descriptors by inode. None when the tables cannot be read."""
    rows = inet_rows()
    if rows is None:
        return None
    held: set[str] = set()
    for pid in pids:
        held |= socket_inodes(pid)
    return frozenset((table, local) for table, local, inode in rows if inode in held)


class SocketCensus:
    """R27's observer of what the player binds: the inet sockets of the
    watched pids (inet_sockets), read every 10 ms on a thread of this
    process from construction until stop(), which reads once more. `changes`
    is every distinct reading with the time it was first made, so a check
    can ask what was held over a stretch; `reads` counts the readings that
    could be made. A socket held for less than one interval can be missed:
    MEASURED on FFmpeg n9.1, the rtp demuxer's first open (it reads one
    datagram and closes) was seen for one reading in some runs and for none
    in others, and its second open is held for as long as the file plays."""

    def __init__(self) -> None:
        self.pids: list[int] = []
        self.changes: list[tuple[float, frozenset]] = []
        self.reads = 0
        self.done = threading.Event()
        self.thread = threading.Thread(target=self.poll, daemon=True)
        self.thread.start()

    def watch(self, pid: int) -> None:
        with LOCK:
            if pid not in self.pids:
                self.pids.append(pid)

    def read(self) -> None:
        with LOCK:
            pids = list(self.pids)
        held = inet_sockets(pids)
        if held is None:
            return
        with LOCK:
            self.reads += 1
            if not self.changes or self.changes[-1][1] != held:
                self.changes.append((time.monotonic(), held))

    def poll(self) -> None:
        while not self.done.is_set():
            self.read()
            self.done.wait(0.01)

    def since(self, start: float) -> list[frozenset]:
        """Every reading that held at `start` or was made after it."""
        with LOCK:
            changes = list(self.changes)
        out = [held for t, held in changes if t >= start]
        before = [held for t, held in changes if t < start]
        return before[-1:] + out

    def now(self) -> frozenset:
        with LOCK:
            return self.changes[-1][1] if self.changes else frozenset()

    def stop(self) -> int:
        self.done.set()
        self.thread.join(2.0)
        self.read()
        with LOCK:
            return self.reads


ETH_P_ALL, ETH_P_IP, ETH_P_IPV6 = 0x0003, 0x0800, 0x86DD
SOL_PACKET, PACKET_STATISTICS = 263, 6


class PacketCapture:
    """R27's observer of what the player sends: an AF_PACKET socket for
    every protocol on every interface of this namespace, read on a thread of
    this process from construction until stop(). Each frame is filed by what
    it is: a UDP datagram under (source address, source port, destination
    address, destination port), anything else under its IP protocol number
    or its ethertype. A datagram on loopback is seen twice, once leaving and
    once arriving, so the counts are frames, not datagrams. `drops` is the
    kernel's own count of frames this socket could not be given (None when
    it could not be read): a capture that dropped one proves nothing about
    what it did not see."""

    def __init__(self) -> None:
        self.flows: dict[tuple[str, int, str, int], int] = {}
        self.other: dict[str, int] = {}
        self.frames = 0
        self.drops: int | None = None
        self.error = ""
        self.done = threading.Event()
        self.sock = None
        try:
            self.sock = socket.socket(socket.AF_PACKET, socket.SOCK_DGRAM, socket.htons(ETH_P_ALL))
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
            self.sock.settimeout(0.2)
        except OSError as error:
            self.error = "%s" % error
            self.done.set()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def file(self, proto: int, data: bytes) -> None:
        if proto == ETH_P_IP and len(data) >= 20:
            ihl = (data[0] & 0x0F) * 4
            if data[9] == 17 and len(data) >= ihl + 4:
                sport, dport = struct.unpack("!HH", data[ihl:ihl + 4])
                key = (socket.inet_ntoa(data[12:16]), sport, socket.inet_ntoa(data[16:20]), dport)
                self.flows[key] = self.flows.get(key, 0) + 1
                return
            name = "ip protocol %d" % data[9]
        elif proto == ETH_P_IPV6 and len(data) >= 44:
            if data[6] == 17:
                sport, dport = struct.unpack("!HH", data[40:44])
                key = (socket.inet_ntop(socket.AF_INET6, data[8:24]), sport,
                       socket.inet_ntop(socket.AF_INET6, data[24:40]), dport)
                self.flows[key] = self.flows.get(key, 0) + 1
                return
            name = "ipv6 next header %d" % data[6]
        else:
            name = "ethertype 0x%04x" % proto
        self.other[name] = self.other.get(name, 0) + 1

    def read(self) -> None:
        while self.sock is not None and not self.done.is_set():
            try:
                data, addr = self.sock.recvfrom(128)
            except socket.timeout:
                continue
            except OSError as error:
                self.error = "%s" % error
                break
            with LOCK:
                self.frames += 1
                self.file(addr[1], data)

    def seen(self, sport: int, dport: int) -> int:
        with LOCK:
            return sum(n for (_, sp, _, dp), n in self.flows.items() if sp == sport and dp == dport)

    def stop(self) -> None:
        self.done.set()
        self.thread.join(2.0)
        if self.sock is not None:
            try:
                _, self.drops = struct.unpack("II", self.sock.getsockopt(SOL_PACKET, PACKET_STATISTICS, 8))
            except OSError:
                self.drops = None
            self.sock.close()


def group_socket(group: tuple[str, int]) -> socket.socket:
    """A UDP socket bound to a multicast group's own address and port and
    joined to it on loopback, as the player's sockets are bound."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(group)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(group[0]) + socket.inet_aton(LO_IP))
    return s


class ExtensionSender:
    """R27's third sender, a thread of this process: every RTP datagram
    ffmpeg sends to R27_RTP, sent on to R27_EXT from port 15008 with a
    header extension added. ffmpeg's rtp muxer cannot write one. The header
    grows from twelve bytes to twenty: the first byte's X bit is set (0x80
    becomes 0x90), and the extension is `be de 00 01` (profile, one word)
    and `47 1f ff 10`, a transport-stream sync byte where a demuxer fed the
    header would take it for a packet."""

    EXTENSION = bytes((0xBE, 0xDE, 0x00, 0x01, 0x47, 0x1F, 0xFF, 0x10))

    def __init__(self) -> None:
        self.sent = 0
        self.error = ""
        self.done = threading.Event()
        self.rx = self.tx = None
        try:
            self.rx = group_socket(R27_RTP)
            self.rx.settimeout(0.2)
            self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.tx.bind((LO_IP, R27_SENDER_PORTS["ext"]))
            self.tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(LO_IP))
        except OSError as error:
            self.error = "%s" % error
            self.done.set()
        self.thread = threading.Thread(target=self.relay, daemon=True)
        self.thread.start()

    def relay(self) -> None:
        while not self.done.is_set():
            try:
                data = self.rx.recv(2048)
            except socket.timeout:
                continue
            except OSError as error:
                self.error = "%s" % error
                break
            # RTP version 2 with no extension and no CSRC of its own.
            if len(data) < 12 or data[0] != 0x80:
                continue
            try:
                self.tx.sendto(bytes((0x90,)) + data[1:12] + self.EXTENSION + data[12:], R27_EXT)
                self.sent += 1
            except OSError as error:
                self.error = "%s" % error
                break

    def stop(self) -> None:
        self.done.set()
        self.thread.join(2.0)
        for s in (self.rx, self.tx):
            if s is not None:
                s.close()


# What the MPEG-TS demuxer logs when it is fed bytes that are not its own
# packets (FFmpeg's demux.c and mpegts.c): none of them is the decoder's, so
# a stream joined in the middle of a picture logs none.
R27_DAMAGE = ("Packet corrupt", "PES packet size mismatch", "Continuity check failed")


def r27_lists(rig: Rig) -> tuple | None:
    """The two lists the player's demuxer map holds now, or None."""
    ok, demuxer = rig.ipc("get_property", "demuxer-lavf-o")
    if not ok or not isinstance(demuxer, dict):
        return None
    return demuxer.get("format_whitelist"), demuxer.get("protocol_whitelist")


def r27_player(rig: Rig, census: SocketCensus) -> list[int]:
    """The live mpv processes of this run, each handed to the census."""
    live = [pid for pid, what in rig.seen.items() if what == "mpv" and rig.ours(pid) == "mpv"]
    for pid in live:
        census.watch(pid)
    return live


def r27(rig: Rig) -> None:
    label = "R27 rtp"
    udp_url = "udp://%s:%d" % R27_UDP
    rtp_url = "rtp://%s:%d" % R27_RTP
    ext_as_udp = "udp://%s:%d" % R27_EXT
    rtp_pair = frozenset((("udp", "%s:%d" % R27_RTP), ("udp", "%s:%d" % (R27_RTP[0], R27_RTP[1] + 1))))
    ext_pair = frozenset((("udp", "%s:%d" % R27_EXT), ("udp", "%s:%d" % (R27_EXT[0], R27_EXT[1] + 1))))
    udp_one = frozenset((("udp", "%s:%d" % R27_UDP),))
    # Everything the player may ever hold in this case: the three channels'
    # own group addresses, each on its port and, for rtp, the next one.
    groups = rtp_pair | ext_pair | udp_one

    def show(held) -> str:
        return ", ".join("%s %s" % pair for pair in sorted(held)) or "none"

    # -- the premises: multicast on loopback, the observers, the senders
    done = [run(argv, timeout=10) for argv in (["ip", "link", "set", "lo", "multicast", "on"],
                                               ["ip", "route", "replace", "224.0.0.0/4", "dev", "lo"])]
    rig.check("%s premise: this namespace's loopback carries multicast (the flag is set and 224.0.0.0/4 routes to it)"
              % label, all(d.returncode == 0 for d in done), "; ".join(d.stderr.strip()[-120:] for d in done))
    capture = PacketCapture()
    census = SocketCensus()
    control = None
    try:
        control = group_socket(R27_CONTROL)
        control.sendto(b"relay rig control", (R27_CONTROL[0], R27_CONTROL[1] + 1))
    except OSError as error:
        print("NOTE %s: the control socket failed: %s" % (label, error), flush=True)
    rig.check("%s premise: the capture is open, and it sees a datagram sent from a socket bound to a group address"
              " (the control, from port %d)" % (label, R27_CONTROL[1]),
              capture.error == "" and wait_until(lambda: capture.seen(R27_CONTROL[1], R27_CONTROL[1] + 1) > 0, 3),
              capture.error or "no frame from port %d of %d seen" % (R27_CONTROL[1], capture.frames))
    own = inet_sockets([os.getpid()])
    rig.check("%s premise: the socket census reads this process's own group-bound control socket and its own TCP"
              " listeners" % label,
              own is not None and ("udp", "%s:%d" % R27_CONTROL) in own and any(t == "tcp" for t, _ in own),
              "it read %s" % (show(own) if own is not None else "nothing"))
    ext = ExtensionSender()
    clip = os.path.join(WWW, "r27.ts")
    sender = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-re", "-i", clip, "-map", "0", "-c", "copy"]
    senders = []
    # The senders start inside the try: an end of this rig between their
    # start and the steps would otherwise leave two ffmpeg processes sending
    # the whole clip with nothing to stop them (the recheck's reading).
    try:
        for argv in (sender + ["-f", "mpegts", "%s?pkt_size=1316&localport=%d" % (udp_url, R27_SENDER_PORTS["udp"])],
                     sender + ["-f", "rtp_mpegts", "%s?localrtpport=%d&localrtcpport=%d"
                               % (rtp_url, R27_SENDER_PORTS["rtp"], R27_SENDER_PORTS["rtcp"])]):
            senders.append(subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL, preexec_fn=no_core))
        flowing = wait_until(lambda: capture.seen(R27_SENDER_PORTS["udp"], R27_UDP[1]) > 0
                             and capture.seen(R27_SENDER_PORTS["rtp"], R27_RTP[1]) > 0
                             and capture.seen(R27_SENDER_PORTS["ext"], R27_EXT[1]) > 0, 10)
        rig.check("%s premise: the three senders are sending (MPEG-TS over udp, rtp_mpegts, and rtp with a header"
                  " extension), each from its own port" % label, flowing and ext.error == "",
                  "udp %d, rtp %d, extension %d frame(s); %s"
                  % (capture.seen(R27_SENDER_PORTS["udp"], R27_UDP[1]),
                     capture.seen(R27_SENDER_PORTS["rtp"], R27_RTP[1]),
                     capture.seen(R27_SENDER_PORTS["ext"], R27_EXT[1]), ext.error or "no sender error"))
        r27_steps(rig, label, census, udp_url, rtp_url, ext_as_udp, rtp_pair, ext_pair, udp_one, groups, show)
    finally:
        rig.stop()
        time.sleep(0.3)
        for proc in senders:
            proc.terminate()
        for proc in senders:
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(5)
        ext.stop()
        time.sleep(0.3)
        reads = census.stop()
        capture.stop()
        if control is not None:
            control.close()
    # -- what the player bound, over its whole life
    with LOCK:
        held = sorted(set().union(*[h for _, h in census.changes])) if census.changes else []
    rig.check("%s: every inet socket a player of this case ever held was a UDP socket bound to a channel's own group"
              " address, on its port or the next one: no wildcard, unicast, TCP or raw socket (%d readings)"
              % (label, reads), reads > 0 and bool(held) and set(held) <= groups,
              "it held %s" % show(held))
    # -- what the player sent: nothing
    ours = set(R27_SENDER_PORTS[k] for k in ("udp", "rtp", "rtcp", "ext"))
    with LOCK:
        flows = dict(capture.flows)
        other = dict(capture.other)
        frames = capture.frames
    foreign = sorted((key, n) for key, n in flows.items()
                     if key[1] not in ours and (key[1], key[3]) != (R27_CONTROL[1], R27_CONTROL[1] + 1))
    rig.check("%s: the capture ran from before the player's start until after its stop and dropped no frame"
              " (%d frames)" % (label, frames), capture.error == "" and capture.drops == 0 and frames > 0,
              "error %r, drops %r" % (capture.error, capture.drops))
    rig.check("%s: the player sent no datagram: every UDP datagram captured came from a port of this rig's own"
              " senders (%d flow(s))" % (label, len(flows)), not foreign and len(flows) >= 4,
              "; ".join("%s:%d -> %s:%d x%d" % (key + (n,)) for key, n in foreign[:6]) or "too few flows")
    # A socket held for less than the census's 10 ms is seen only by what it
    # sent. The check above reads UDP flows alone, so a TCP connection
    # attempt that short would pass both; this one reads the frames filed as
    # TCP (the recheck's stand-in: one attempt to a closed loopback port
    # passed every other check of the case). Nothing in this case speaks
    # TCP: no channel of it is an http one.
    tcp = sorted(item for item in other.items() if item[0] in ("ip protocol 6", "ipv6 next header 6"))
    rig.check("%s: nothing in this namespace made a TCP connection attempt while the case ran: the capture filed no"
              " frame as TCP" % label, not tcp, ", ".join("%s x%d" % item for item in tcp))
    for key, n in sorted(flows.items()):
        print("NOTE %s flow: %s:%d -> %s:%d, %d frame(s)" % ((label,) + key + (n,)), flush=True)
    print("NOTE %s: frames that are not UDP datagrams (the kernel's own group membership reports are ip protocol 2):"
          " %s" % (label, ", ".join("%s x%d" % item for item in sorted(other.items())) or "none"), flush=True)


def r27_steps(rig: Rig, label: str, census: SocketCensus, udp_url: str, rtp_url: str, ext_as_udp: str,
              rtp_pair: frozenset, ext_pair: frozenset, udp_one: frozenset, groups: frozenset, show) -> None:
    def on_udp(why: str) -> bool:
        """Back to a player on the udp channel when the last step ended
        it, so that each step is judged on its own."""
        if r27_player(rig, census):
            return True
        print("NOTE %s: no player was left %s; starting one on the udp channel again" % (label, why), flush=True)
        reply = rig.start("pub", "R27 udp")
        r27_player(rig, census)
        return first_state(reply) == "playing"

    # A: a start on the udp channel, and the lists every later step is held to.
    reply = rig.start("pub", "R27 udp")
    r27_player(rig, census)
    rig.check("%s premise: a start on the udp multicast channel plays" % label,
              first_state(reply) == "playing" and rig.playing(), "got %s/%s" % (code(reply), first_state(reply)))
    pins = r27_lists(rig)
    rig.check("%s premise: the player's demuxer map holds a format list and a protocol list, and neither names rtp"
              % label, pins is not None and all(isinstance(v, str) and v and "rtp" not in v.split(",") for v in pins),
              "it holds %r" % (pins,))
    print("NOTE %s: the pinned lists, as the player holds them: %r" % (label, pins), flush=True)

    # B: the helper's zap to the rtp channel.
    since = time.monotonic()
    zapped = rig.zap("pub", "R27 rtp")
    plays = (zapped or {}).get("ok") is True and rig.playing()
    ok, route = rig.ipc("get_property", "file-format")
    route = route if ok else None
    rig.check("%s: zapped to from the udp channel, the rtp channel plays (time-pos moves)" % label, plays,
              "got %s; file-format %r; player alive %s" % (code(zapped), route, bool(rig.alive())))
    print("NOTE %s: the route seen for the rtp channel: file-format %r (`rtp` is FFmpeg's rtp demuxer, mpv 0.42's"
          " route; `mpegts` is an mpv whose stream layer opens rtp itself)" % (label, route), flush=True)
    lists = r27_lists(rig)
    rig.check("%s: while the rtp channel plays the map's lists are that file's own, the format list rtp,mpegts and"
              " the protocol list rtp,udp" % label, lists == ("rtp,mpegts", "rtp,udp"), "it holds %r" % (lists,))
    time.sleep(0.5)
    steady = time.monotonic()
    time.sleep(1.0)
    during = census.since(steady)
    rig.check("%s: while the rtp channel plays the player's only inet sockets are two UDP sockets bound to the group"
              " address, on the channel's port and the next one" % label,
              bool(during) and all(held == rtp_pair for held in during),
              "it held %s" % "; then ".join(show(held) for held in during[:4]))
    seen = set().union(*census.since(since)) if census.since(since) else set()
    rig.check("%s: from the zap on the player held no socket but the udp channel's own and that pair" % label,
              bool(seen) and seen <= (rtp_pair | udp_one), "it held %s" % show(seen))

    # B2 (D-HOST-24, 2026-12-12): the helper's own probe while the rtp
    # channel plays, twice, as the shell runs it at a reattach. It read the
    # file's own lists as two pins not held, wrote the pins over them,
    # marked the player and answered `migrated`. Placed after B's own
    # checks: on a helper that still does that, nothing above is spoiled.
    settled = {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": False}
    probes = [rig.probe() for _ in range(2)]
    rig.check("%s: two helper probes while the rtp channel plays each answer that nothing had to change"
              " (tls.migrated false, certificates verified, no stream option, 0 pins not held)" % label,
              probes == [settled, settled], "they answered %r" % (probes,))
    lists = r27_lists(rig)
    rig.check("%s: after those probes the map's lists are still the rtp file's own" % label,
              lists == ("rtp,mpegts", "rtp,udp"), "it holds %r" % (lists,))
    ok, word = rig.ipc("get_property", "user-data/omarchy-iptv-tls")
    rig.check("%s: and the player carries no `migrated` mark" % label, not (ok and word == "migrated"),
              "user-data/omarchy-iptv-tls reads %r" % (word,))
    steady = time.monotonic()
    still = rig.playing()
    during = census.since(steady)
    rig.check("%s: and the rtp channel still plays (time-pos moves), on the same two group-bound UDP sockets"
              % label, still and bool(during) and all(held == rtp_pair for held in during),
              "plays %s; it held %s" % (still, "; then ".join(show(held) for held in during[:4])))
    # The control: the acceptance is exact. ANOTHER client widens the
    # protocol list by one name while the rtp file plays; the next probe
    # must read a changed player. (The file that is open keeps what it was
    # opened with, so the channel plays on.)
    sent, _ = rig.ipc("change-list", "demuxer-lavf-o", "append", "protocol_whitelist=rtp,udp,tcp")
    widened = r27_lists(rig)
    tls = rig.probe()
    after = r27_lists(rig)
    ok, word = rig.ipc("get_property", "user-data/omarchy-iptv-tls")
    rig.check("%s control: with the protocol list widened by another client (it read %r), the next probe answers"
              " migrated true, leaves the pinned lists in the map and marks the player"
              % (label, widened[1] if widened else None),
              bool(sent) and widened is not None and widened[1] == "rtp,udp,tcp"
              and tls == dict(settled, migrated=True) and pins is not None and after == pins
              and ok and word == "migrated",
              "sent %s; the probe answered %r; the map holds %r; the mark reads %r" % (bool(sent), tls, after, word))

    # C: the helper's zap back to the udp channel.
    on_udp("after the rtp zap") if not rig.alive() else None
    zapped = rig.zap("pub", "R27 udp")
    rig.check("%s: zapped back to, the udp channel plays" % label, (zapped or {}).get("ok") is True and rig.playing(),
              "got %s" % code(zapped))
    lists = r27_lists(rig)
    rig.check("%s: after the rtp file the map reads the pinned lists again" % label,
              pins is not None and lists == pins, "it holds %r" % (lists,))
    # D-HOST-24: and a probe there, on the pins, has nothing to change (the
    # helper's load cleared the mark the control left).
    tls = rig.probe()
    rig.check("%s: back on the udp channel a probe answers that nothing had to change, and the map still reads the"
              " pinned lists" % label, tls == settled and pins is not None and r27_lists(rig) == pins,
              "it answered %r; the map holds %r" % (tls, r27_lists(rig)))

    # D: a stream whose RTP header carries an extension.
    tap = LogTap(rig.sock)
    zapped = rig.zap("pub", "R27 rtp extension")
    plays = (zapped or {}).get("ok") is True and rig.playing()
    ok, ext_route = rig.ipc("get_property", "file-format")
    time.sleep(4.0)
    still = rig.playing(4.0)
    lines = tap.stop()
    damage = [line for line in lines if any(word in line for word in R27_DAMAGE)]
    rig.check("%s: the rtp channel whose header carries an extension (first byte 0x90) plays, and goes on playing"
              % label, tap.ok and plays and still, "got %s; file-format %r" % (code(zapped), ext_route if ok else None))
    held = census.now()
    rig.check("%s: and it holds that channel's own pair of group-bound UDP sockets and nothing else" % label,
              held == ext_pair, "it holds %s" % show(held))
    if not plays or (ok and ext_route == "rtp"):
        rig.check("%s: mpv's log of those seconds holds no line of a transport stream fed the header (%s)"
                  % (label, ", ".join(R27_DAMAGE)), plays and not damage,
                  "plays %s; %d line(s) of %d, first: %s"
                  % (plays, len(damage), len(lines), damage[0][:200] if damage else "none"))
    else:
        rig.check("%s: (not asserted on this route: file-format %r, so the bytes went through the MPEG-TS demuxer,"
                  " which logged %d damage line(s))" % (label, ext_route if ok else None, len(damage)), plays)

    # E: ANOTHER client ends the rtp file with a plain load: no helper write
    # comes between, so what the map holds now is what mpv put back. The
    # load is the same extension stream handed over as udp://, the control
    # for D: fed the header, the MPEG-TS demuxer says so.
    if not rig.alive():
        on_udp("after the extension channel")
    before = r27_lists(rig)
    tap = LogTap(rig.sock)
    sent, _ = rig.ipc("loadfile", ext_as_udp)
    plays = bool(sent) and rig.playing()
    lists = r27_lists(rig)
    rig.check("%s: an rtp file ended by another client's plain load, with no helper write between, leaves the pinned"
              " lists in the map (it held %r while the rtp file played)" % (label, before),
              pins is not None and before == ("rtp,mpegts", "rtp,udp") and plays and lists == pins,
              "plays %s; it holds %r" % (plays, lists))

    def damaged() -> bool:
        with LOCK:
            return any(word in line for line in tap.lines for word in R27_DAMAGE)
    told = wait_until(damaged, 12)
    lines = tap.stop()
    damage = [line for line in lines if any(word in line for word in R27_DAMAGE)]
    rig.check("%s control: the same extension stream handed to the player as udp:// logs such lines (the tap sees"
              " them, and the stream carries the extension)" % label, tap.ok and told,
              "%d line(s) of %d logged" % (len(damage), len(lines)))
    for line in damage[:1]:
        print("NOTE %s control log (%d such line(s)): %s" % (label, len(damage), line[:200]), flush=True)

    # F: the helper's zap to the rtp channel again, from a file it did not load.
    on_udp("after the plain udp load") if not rig.alive() else None
    zapped = rig.zap("pub", "R27 rtp")
    plays = (zapped or {}).get("ok") is True and rig.playing()
    rig.check("%s: zapped to again, the rtp channel plays" % label, plays, "got %s" % code(zapped))

    # F2 (D-PLY-110, 2026-12-12): the same address written `RTP://` in the
    # playlist. The gate admitted it and gave it the rtp load's lists, and
    # the player, which compares a scheme exactly, could not open it.
    on_udp("after the second rtp zap") if not rig.alive() else None
    zapped = rig.zap("pub", "R27 rtp capitals")
    plays = (zapped or {}).get("ok") is True and rig.playing()
    ok, handed = rig.ipc("get_property", "path")
    rig.check("%s: the rtp channel written RTP:// plays (time-pos moves), handed to the player as rtp:// with the"
              " rest of the address as written" % label, plays and ok and handed == rtp_url,
              "got %s; plays %s; the player's path reads %r; player alive %s"
              % (code(zapped), plays, handed if ok else None, bool(rig.alive())))
    lists = r27_lists(rig)
    tls = rig.probe() if rig.alive() else None
    rig.check("%s: and it holds the rtp file's own lists, which a probe leaves alone (tls.migrated false)" % label,
              lists == ("rtp,mpegts", "rtp,udp") and tls == settled and r27_lists(rig) == lists,
              "it holds %r; the probe answered %r" % (lists, tls))

    # G: a plain load of the same rtp address, with no per-file options, is
    # refused against the pinned lists. A failed load ends a player started
    # `--idle=once`, and its last log lines with it (F-HARNESS-156), so the
    # rig keeps this one past the load and waits for the line it counts.
    if not rig.alive():
        on_udp("after the RTP:// zap")
    kept = rig.keep_past_a_failed_load()
    tap = LogTap(rig.sock)
    since = time.monotonic()
    sent, _ = rig.ipc("loadfile", rtp_url)

    def refused_line() -> bool:
        with LOCK:
            return any("not on whitelist" in line for line in tap.lines)
    wait_until(lambda: refused_line() or not rig.alive(), 10)
    time.sleep(0.5)
    ok, idle = rig.ipc("get_property", "idle-active")
    moving = bool(rig.alive()) and not (ok and idle is True) and rig.playing(3.0)
    lines = tap.stop()
    refusal = [line for line in lines if "not on whitelist" in line]
    if route in ("rtp", None):
        rig.check("%s: another client's plain loadfile of the same rtp address, with no per-file options, is refused"
                  " against the pinned lists and does not play" % label,
                  tap.ok and kept and bool(sent) and bool(refusal) and not moving,
                  "sent %s; kept past a failed load %s; %d whitelist line(s) of %d; time-pos moving %s"
                  % (bool(sent), kept, len(refusal), len(lines), moving))
    else:
        rig.check("%s: (not asserted on this route: file-format %r, an mpv whose stream layer opens rtp itself; the"
                  " plain load logged %d whitelist line(s) and time-pos moving reads %s)"
                  % (label, route, len(refusal), moving), tap.ok and bool(sent))
    for line in refusal[:1]:
        print("NOTE %s log: %s" % (label, line[:240]), flush=True)
    seen = set().union(*census.since(since)) if census.since(since) else set()
    rig.check("%s: and from that plain load on the player held no socket but those of the file it replaced"
              % label, seen <= (rtp_pair | udp_one), "it held %s" % show(seen))


# ------------------------------------------------------------------ R28

# What only the playing address holds: a marked path and query, and the
# server's address. A probe's output is searched for each (J18).
R28_PIECES = ("r28mark", "zzR28KEYzz", "qqR28VALqq", PUB_IP, "rtsp://")


def r28_probe(rig: Rig) -> tuple[dict | None, list[str]]:
    """One `player probe` of the helper, as the shell runs it at a
    reattach, without an owner claim: its `tls` object (None when the reply
    carries none), and each of R28_PIECES its stdout or stderr holds."""
    done = run([sys.executable, "-I", rig.helper, "player", "probe", "--socket", rig.sock, "--ipc-timeout", "3"],
               timeout=60, env=rig.env())
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    try:
        tls = json.loads(lines[-1]).get("tls") if lines else None
    except (ValueError, AttributeError):
        tls = None
    pieces = [piece for piece in R28_PIECES if piece in done.stdout or piece in done.stderr]
    return (tls if isinstance(tls, dict) else None), pieces


def r28(rig: Rig) -> None:
    label = "R28 rtsp probe"
    address = "%s/live/r28mark?zzR28KEYzz=qqR28VALqq" % RTSP
    listing = os.path.join(rig.work, "r28.m3u")
    with open(listing, "w") as fh:
        fh.write("#EXTM3U\n#EXTINF:-1,R28 local rtsp\n%s\n" % address)
    cache = os.path.join(rig.work, "cache-r28")
    os.makedirs(cache, mode=0o700, exist_ok=True)
    _, reply, _ = rig.helper_run(["playlist", "--cache-dir", cache, "--timeout", "10"],
                                 {"OMARCHY_IPTV_URL": "file://" + listing, "OMARCHY_IPTV_ORIGIN": "user"})
    cid, local = None, None
    try:
        with open(os.path.join(cache, "channels.json")) as fh:
            document = json.load(fh)
        local = document.get("sourceLocal")
        cid = [c["id"] for c in document.get("channels", []) if c.get("name") == "R28 local rtsp"][0]
    except (OSError, ValueError, KeyError, IndexError, AttributeError):
        pass
    rig.check("%s premise: a playlist read from a local file parsed, as a local source, with its one rtsp channel"
              % label, code(reply) == "ok" and cid is not None and local is True,
              "got %s; sourceLocal %r; the channel's id %s" % (code(reply), local, "read" if cid else "missing"))
    if cid is None:
        return
    try:
        since = mark()
        # No transport token (Rig.MPV_ARGS carries --rtsp-transport=udp for
        # R14): mpv's own default asks for TCP interleaved, which this
        # rig's server streams.
        args = ["player", "start", "--socket", rig.sock, "--id", cid, "--cache-dir", cache,
                "--first-load-timeout", "8", "--spawn-timeout", "10"]
        for token in ("--vo=null", "--ao=null", "--force-window=no"):
            args.append("--mpv-arg=" + token)
        _, reply, _ = rig.helper_run(args, timeout=90)
        rig.note_players()
        plays = first_state(reply) == "playing" and rig.playing()
        lists = r27_lists(rig)
        own = lists is not None and isinstance(lists[1], str) and lists[1].endswith(",rtp,udp")
        ok, path = rig.ipc("get_property", "path")
        marked = bool(ok) and isinstance(path, str) and all(piece in path for piece in R28_PIECES)
        setups = [e.get("transport", "") for e in hits("rtsp", "", since) if e["method"] == "SETUP"]
        rig.check("%s premise: the helper's start plays the channel over TCP interleaved, the map's protocol list"
                  " is its load's own (a list that ends `,rtp,udp`), and the player's `path` holds every piece the"
                  " probes' output is searched for" % label,
                  plays and own and marked and bool(setups) and all("interleaved" in t for t in setups),
                  "got %s/%s, plays %s; the map holds %r; path marked %s; transports %r"
                  % (code(reply), first_state(reply), plays, lists, marked, setups))
        settled = {"verify": True, "optionCount": 0, "unpinned": 0, "migrated": False}
        answers = [r28_probe(rig) for _ in range(2)]
        rig.check("%s: two helper probes while the rtsp channel plays each answer that nothing had to change"
                  " (tls.migrated false, certificates verified, no stream option, 0 pins not held)" % label,
                  [tls for tls, _ in answers] == [settled, settled],
                  "they answered %r" % ([tls for tls, _ in answers],))
        after = r27_lists(rig)
        ok, word = rig.ipc("get_property", "user-data/omarchy-iptv-tls")
        rig.check("%s: after those probes the map's lists are what the load left, and the player carries no"
                  " `migrated` mark" % label, own and after == lists and not (ok and word == "migrated"),
                  "it holds %r; user-data/omarchy-iptv-tls reads %r" % (after, word))
        rig.check("%s: and the rtsp channel still plays (time-pos moves)" % label, rig.playing(),
                  "alive %s" % bool(rig.alive()))
        # The control: the acceptance is exact. ANOTHER client adds one
        # more protocol while the rtsp file plays; the next probe must read
        # a changed player and leave the pins, which are the load's own
        # lists without `,rtp,udp`. (The open file keeps what it was opened
        # with.)
        wider = "%s,rtmp" % (lists[1] if own else "")
        pinned = (lists[0], lists[1][:-len(",rtp,udp")]) if own else None
        sent, _ = rig.ipc("change-list", "demuxer-lavf-o", "append", "protocol_whitelist=" + wider)
        widened = r27_lists(rig)
        tls, pieces = r28_probe(rig)
        final = r27_lists(rig)
        ok, word = rig.ipc("get_property", "user-data/omarchy-iptv-tls")
        rig.check("%s control: with one more protocol added by another client (it read %r), the next probe answers"
                  " migrated true, leaves the pinned lists in the map and marks the player"
                  % (label, widened[1] if widened else None),
                  bool(sent) and widened is not None and widened[1] == wider and tls == dict(settled, migrated=True)
                  and pinned is not None and final == pinned and bool(ok) and word == "migrated",
                  "sent %s; the probe answered %r; the map holds %r; the mark reads %r" % (bool(sent), tls, final, word))
        leaked = sorted(set(piece for _, found in answers for piece in found) | set(pieces))
        rig.check("%s: none of the three probes printed a piece of the playing address (stdout and stderr searched"
                  " for %s)" % (label, ", ".join(R28_PIECES)), marked and not leaked,
                  "path marked %s; found %r" % (marked, leaked))
    finally:
        rig.stop()


# ------------------------------------------------------------------ R29

class DatagramSink:
    """R29's sink: a UDP socket bound to 127.0.0.1 on `port`, which answers
    nothing and records every datagram it receives: when, the port it came
    from, and its first four bytes. An SRT caller's handshake is a control
    packet of type 0, so it begins 80 00."""

    def __init__(self, port: int) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((LO_IP, port))
        self.sock.settimeout(0.1)
        self.seen: list[tuple[float, int, bytes]] = []
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self) -> None:
        while not self.stopping.is_set():
            try:
                data, peer = self.sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                return
            with LOCK:
                self.seen.append((time.monotonic(), peer[1], data[:4]))

    def since(self, start: float, but: int = 0) -> list[tuple[float, int, bytes]]:
        """Every datagram received at or after `start`, leaving out those
        from source port `but` (the rig's own premise datagram)."""
        with LOCK:
            return [item for item in self.seen if item[0] >= start and item[1] != but]

    def stop(self) -> None:
        self.stopping.set()
        self.thread.join(timeout=2)
        self.sock.close()


def r29_parse(rig: Rig, key: str, url: str) -> tuple[dict, dict]:
    """The helper's `playlist` of `url` into a cache of its own, kept as
    rig.caches[key] with its channels' ids as rig.ids[key]: (the reply,
    channels.json), each {} when it could not be read."""
    cache = os.path.join(rig.work, "cache-" + key)
    os.makedirs(cache, mode=0o700, exist_ok=True)
    _, reply, _ = rig.helper_run(["playlist", "--cache-dir", cache, "--timeout", "10"],
                                 {"OMARCHY_IPTV_URL": url, "OMARCHY_IPTV_ORIGIN": "user"})
    try:
        with open(os.path.join(cache, "channels.json")) as fh:
            document = json.load(fh)
        ids = {c["name"]: c["id"] for c in document.get("channels", [])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        document, ids = {}, {}
    rig.caches[key], rig.ids[key] = cache, ids
    return reply or {}, document


def r29_show(found: list[tuple[float, int, bytes]], start: float) -> str:
    if not found:
        return "none arrived"
    return "%d arrived, the first %.2f s after, beginning %s" % (
        len(found), found[0][0] - start, " ".join(sorted(set(item[2].hex() for item in found))))


def r29(rig: Rig) -> None:
    label = "R29 srt on the list's port number"
    port = PORTS["lpl"]
    sink = DatagramSink(port)
    try:
        # The premise: the sink counts what is sent to it.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as own:
            own.bind((LO_IP, 0))
            mine = own.getsockname()[1]
            own.sendto(b"r29 premise", (LO_IP, port))
            counted = wait_until(lambda: any(item[1] == mine for item in sink.since(0.0)), 2)
        rig.check("%s premise: a datagram this rig sends to UDP %s:%d is counted by the sink bound there, beside"
                  " the playlist's TCP server on the same number" % (label, LO_IP, port), counted)

        # (a) The parse of the loopback playlist.
        reply, document = r29_parse(rig, "r29", LPL + "/r29/list.m3u")
        channels = document.get("channels", []) if isinstance(document.get("channels"), list) else []
        kept = [c for c in channels if c.get("url") == R29_SRT]
        warnings = reply.get("warnings") if isinstance(reply.get("warnings"), list) else []
        rig.check("%s premise: the playlist at %s/r29/list.m3u parsed as a loopback source on port %d, with its"
                  " http channel on its own port" % (label, LPL, port),
                  code(reply) == "ok" and R29_HTTP_NAME in rig.ids["r29"]
                  and (document.get("sourceClass"), document.get("sourceLocal"), document.get("sourcePort"))
                  == ("loopback", True, port),
                  "got %s; class %r, local %r, port %r; channels %r"
                  % (code(reply), document.get("sourceClass"), document.get("sourceLocal"),
                     document.get("sourcePort"), sorted(rig.ids["r29"])))
        rig.check("%s (a): the parse skipped the srt entry on the playlist's own port number and counted it (%r)"
                  % (label, R29_SENTENCE), not kept and R29_SENTENCE in warnings,
                  "the cache holds %d such channel(s); the warnings read %r" % (len(kept), warnings))

        # The same entry in a playlist read from a FILE: kept (a control),
        # and the record a parse writes for it, which (b) puts back.
        listing = os.path.join(rig.work, "r29.m3u")
        with open(listing, "w") as fh:
            fh.write("#EXTM3U\n#EXTINF:-1,%s\n%s\n" % (R29_SRT_NAME, R29_SRT))
        file_reply, file_document = r29_parse(rig, "r29f", "file://" + listing)
        records = [c for c in file_document.get("channels", []) if isinstance(c, dict) and c.get("url") == R29_SRT]
        rig.check("%s control: a playlist read from a FILE keeps the same entry" % label,
                  code(file_reply) == "ok" and len(records) == 1 and file_document.get("sourceLocal") is True,
                  "got %s; %d such channel(s); sourceLocal %r"
                  % (code(file_reply), len(records), file_document.get("sourceLocal")))

        # The controls at the sink. The loopback playlist's http channel on
        # its own port plays, and a typed srt address on that port number
        # is the user's own: the player's handshakes arrive.
        try:
            played(rig, "%s control, the playlist's own port over TCP" % label, "r29", R29_HTTP_NAME, "lpl",
                   "/r29/stream.ts", least=1)
            start = time.monotonic()
            _, typed, _ = rig.helper_run(["play", "--socket", rig.sock, "--url", R29_SRT])
            wait_until(lambda: sink.since(start, mine), R29_ARRIVE_S)
            time.sleep(0.5)
            found = sink.since(start, mine)
            rig.check("%s control: the helper's play of a typed --url %s made datagrams arrive at the sink within"
                      " %.0f s, each an SRT handshake (80 00 ..)" % (label, R29_SRT, R29_ARRIVE_S),
                      code(typed) == "ok" and bool(found) and found[0][0] - start <= R29_ARRIVE_S
                      and all(item[2][:2] == b"\x80\x00" for item in found),
                      "the play answered %s; %s" % (code(typed), r29_show(found, start)))
            print("NOTE %s: the typed address: %s" % (label, r29_show(found, start)), flush=True)
        finally:
            rig.stop()

        # (b) The cache as one written before the rule holds it: the
        # channel is put back, as the parse of the file wrote it.
        cache_file = os.path.join(rig.caches["r29"], "channels.json")
        if not kept and records and channels:
            document["channels"] = channels + [records[0]]
            if isinstance(document.get("count"), int):
                document["count"] = len(document["channels"])
            with open(cache_file, "w") as fh:
                json.dump(document, fh)
        try:
            with open(cache_file) as fh:
                held = [c for c in json.load(fh).get("channels", []) if c.get("url") == R29_SRT]
        except (OSError, ValueError, AttributeError):
            held = []
        rig.check("%s premise: the loopback playlist's cache holds the srt channel (%s), with the record the parse"
                  " of the file wrote for it" % (label, "the parse kept it" if kept else "put back"),
                  len(held) == 1 and bool(records) and held[0] == records[0],
                  "the cache holds %r; the file's parse wrote %r" % (held, records))
        if held:
            rig.ids["r29"][R29_SRT_NAME] = held[0].get("id")
        try:
            # The player the control left has gone and sends nothing more.
            time.sleep(1.0)
            start = time.monotonic()
            refusal = rig.start("r29", R29_SRT_NAME)
            returned = time.monotonic()
            rig.check("%s (b): the start on that cached channel answered local_address" % label,
                      code(refusal) == "local_address", "got %s/%s" % (code(refusal), first_state(refusal)))
            time.sleep(R29_QUIET_S)
            found = sink.since(start, mine)
            rig.check("%s (b): no datagram reached the sink from before that start until %.0f s after it returned"
                      " (it took %.1f s)" % (label, R29_QUIET_S, returned - start), not found,
                      r29_show(found, start))
            print("NOTE %s: the start on the cached channel answered %s after %.2f s; at the sink, %s"
                  % (label, code(refusal), returned - start, r29_show(found, start)), flush=True)
        finally:
            rig.stop()

        # Last, so the sink is shown live AFTER that silence: the playlist
        # file's own channel is handed to the player.
        try:
            start = time.monotonic()
            rig.start("r29f", R29_SRT_NAME)
            wait_until(lambda: sink.since(start, mine), R29_ARRIVE_S)
            found = sink.since(start, mine)
            rig.check("%s control: started from the playlist FILE's cache, the same channel is handed to the"
                      " player and its handshakes arrive at the sink" % label,
                      bool(found) and all(item[2][:2] == b"\x80\x00" for item in found), r29_show(found, start))
            print("NOTE %s: the playlist file's channel: %s" % (label, r29_show(found, start)), flush=True)
        finally:
            rig.stop()
    finally:
        rig.stop()
        sink.stop()


def largest_anonymous(pid: int) -> int:
    """R30: the size in bytes of the largest mapping of `pid` that names no
    file and no kernel region (/proc/<pid>/maps: five fields), 0 when the
    file cannot be read."""
    best = 0
    try:
        with open("/proc/%d/maps" % pid) as fh:
            for line in fh:
                fields = line.split()
                if len(fields) != 5:
                    continue
                start, _, end = fields[0].partition("-")
                best = max(best, int(end, 16) - int(start, 16))
    except (OSError, ValueError):
        return 0
    return best


def r30_mpv(rig: Rig) -> int:
    """The one live mpv of this run, or 0."""
    live = [pid for pid, what in rig.seen.items() if what == "mpv" and rig.ours(pid) == "mpv"]
    return live[0] if len(live) == 1 else 0


def r30(rig: Rig) -> None:
    label = "R30 receive buffer"
    ring = R30_MAX * R30_UNIT
    mib = 1024 * 1024
    done = [run(argv, timeout=10) for argv in (["ip", "link", "set", "lo", "multicast", "on"],
                                               ["ip", "route", "replace", "224.0.0.0/4", "dev", "lo"])]
    rig.check("%s premise: this namespace's loopback carries multicast (the flag is set and 224.0.0.0/4 routes"
              " to it)" % label, all(d.returncode == 0 for d in done),
              "; ".join(d.stderr.strip()[-120:] for d in done))

    # (a) The parse of the public list.
    reply, document = r29_parse(rig, "r30", PUB + "/r30/list.m3u")
    channels = document.get("channels", []) if isinstance(document.get("channels"), list) else []
    over = [c for c in channels if isinstance(c, dict) and c.get("url") == R30_OVER]
    warnings = reply.get("warnings") if isinstance(reply.get("warnings"), list) else []
    rig.check("%s premise: the playlist at %s/r30/list.m3u parsed as a public source, with its channels with"
              " no size and at the bound" % (label, PUB),
              code(reply) == "ok" and R30_NONE_NAME in rig.ids["r30"] and R30_AT_NAME in rig.ids["r30"]
              and document.get("sourceLocal") is False,
              "got %s; sourceLocal %r; channels %r" % (code(reply), document.get("sourceLocal"), sorted(rig.ids["r30"])))
    rig.check("%s (a): the parse skipped the entry one over the bound and counted it (%r)" % (label, R30_SENTENCE),
              not over and R30_SENTENCE in warnings,
              "the cache holds %d such channel(s); the warnings read %r" % (len(over), warnings))

    clip = os.path.join(WWW, "r27.ts")
    sender = None
    try:
        sender = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-re", "-i", clip,
                                   "-map", "0", "-c", "copy", "-f", "mpegts",
                                   "udp://%s:%d?pkt_size=1316&localport=%d" % (R30_GROUP + (R30_SENDER_PORT,))],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  preexec_fn=no_core)
        # (b) The control: the channel with no size plays, and the player
        # holds no anonymous mapping of the ring's size, so the check below
        # can only pass on the ring the number asks for.
        started = rig.start("r30", R30_NONE_NAME)
        plays = first_state(started) == "playing" and rig.playing()
        rig.check("%s premise: a start on the channel with no size plays, with ffmpeg sending to the group" % label,
                  plays, "got %s/%s" % (code(started), first_state(started)))
        pid = r30_mpv(rig)
        control = largest_anonymous(pid) if pid else 0
        rig.check("%s (b) control: with no size, the player's largest anonymous mapping is under %d x %d bytes, so"
                  " none of its own is the ring's size" % (label, R30_MAX, R30_UNIT),
                  0 < control < ring, "mpv %d; %d bytes" % (pid, control))
        print("NOTE %s: with no size, mpv %d's largest anonymous mapping is %d bytes (%.1f MiB)"
              % (label, pid, control, control / mib), flush=True)
        # (b) The channel at the bound plays, and the ring is mapped.
        started = rig.start("r30", R30_AT_NAME)
        plays = first_state(started) == "playing" and rig.playing()
        rig.check("%s (b): a start on the channel at the bound plays, with ffmpeg sending to the group" % label,
                  plays, "got %s/%s" % (code(started), first_state(started)))
        pid = r30_mpv(rig)
        size = largest_anonymous(pid) if pid else 0
        rig.check("%s (b): the player's largest anonymous mapping holds the ring the address asks for: at least"
                  " %d x %d bytes and under twice that" % (label, R30_MAX, R30_UNIT),
                  ring <= size < 2 * ring, "mpv %d; %d bytes" % (pid, size))
        print("NOTE %s: at the bound, mpv %d's largest anonymous mapping is %d bytes (%.1f MiB; the ring %.1f MiB)"
              % (label, pid, size, size / mib, ring / mib), flush=True)
        ok, before = rig.ipc("get_property", "path")

        # (c) The over-bound channel, as a cache written before the rule
        # holds it: refused at the start, and the player plays on.
        cache_file = os.path.join(rig.caches["r30"], "channels.json")
        if R30_OVER_NAME not in rig.ids["r30"] and channels:
            at = [c for c in channels if isinstance(c, dict) and c.get("url") == R30_AT]
            if at:
                planted = dict(at[0], url=R30_OVER, name=R30_OVER_NAME, id=str(at[0].get("id")) + "-over")
                document["channels"] = channels + [planted]
                if isinstance(document.get("count"), int):
                    document["count"] = len(document["channels"])
                with open(cache_file, "w") as fh:
                    json.dump(document, fh)
                rig.ids["r30"][R30_OVER_NAME] = planted["id"]
        try:
            with open(cache_file) as fh:
                held = [c for c in json.load(fh).get("channels", []) if c.get("url") == R30_OVER]
        except (OSError, ValueError, AttributeError):
            held = []
        rig.check("%s premise: the cache holds the channel one over the bound (%s)"
                  % (label, "the parse kept it" if over else "put back"), len(held) == 1)
        refusal = rig.start("r30", R30_OVER_NAME)
        ok2, after = rig.ipc("get_property", "path")
        rig.check("%s (c): the start on that cached channel answered unsupported_scheme" % label,
                  code(refusal) == "unsupported_scheme", "got %s/%s" % (code(refusal), first_state(refusal)))
        rig.check("%s (c): the running player's path is unchanged, the channel at the bound, and it plays on" % label,
                  ok and ok2 and before == after == R30_AT and rig.playing(),
                  "path %s before, %s after" % ("the bound's" if before == R30_AT else "another",
                                                "the bound's" if after == R30_AT else "another"))

        # (d) A typed address asking twice the bound is the user's own.
        _, typed, _ = rig.helper_run(["play", "--socket", rig.sock, "--url", R30_TYPED])
        plays = code(typed) == "ok" and rig.playing()
        ok3, path = rig.ipc("get_property", "path")
        pid = r30_mpv(rig)
        wait_until(lambda: largest_anonymous(pid) >= 2 * ring, 5)
        size = largest_anonymous(pid) if pid else 0
        rig.check("%s (d): the helper's play of a typed --url asking twice the bound plays, and the player's largest"
                  " anonymous mapping is then at least %d x %d bytes and under four times the bound's ring"
                  % (label, 2 * R30_MAX, R30_UNIT),
                  plays and ok3 and path == R30_TYPED and 2 * ring <= size < 4 * ring,
                  "the play answered %s; path %s; mpv %d; %d bytes"
                  % (code(typed), "the typed one" if path == R30_TYPED else "another", pid, size))
        print("NOTE %s: typed at twice the bound, mpv %d's largest anonymous mapping is %d bytes (%.1f MiB)"
              % (label, pid, size, size / mib), flush=True)
    finally:
        rig.stop()
        if sender is not None:
            sender.terminate()
            try:
                sender.wait(5)
            except subprocess.TimeoutExpired:
                sender.kill()
                sender.wait(5)


def r22(rig: Rig, label: str, extra: tuple) -> None:
    reply = rig.start("pub", "C1 same-host 302", mpv_extra=extra)
    rig.check("%s premise: the start on a direct stream plays" % label,
              first_state(reply) == "playing" and rig.playing(), "got %s/%s" % (code(reply), first_state(reply)))
    if extra:
        rig.check("%s: the start's reply says the token was dropped" % label,
                  "dropped mpvArg --demuxer-lavf-o-append" in (reply or {}).get("warnings", []),
                  "warnings %r" % (reply or {}).get("warnings"))
    ok, demuxer = rig.ipc("get_property", "demuxer-lavf-o")
    rig.check("%s premise: the player's demuxer-lavf-o reads as a map" % label, ok and isinstance(demuxer, dict))
    # Round 2: asked of the key's ASCII-folded form, which is how FFmpeg's
    # av_dict_get finds it; the lower-case spelling alone stayed green on a
    # map holding PREFER_LIBCURL (rule 14).
    named = [k for k in demuxer if fold(k) == "prefer_libcurl"] if isinstance(demuxer, dict) else []
    rig.check("%s: the map holds no key whose ASCII-folded form is prefer_libcurl once the start's read-back has run"
              % label, isinstance(demuxer, dict) and not named, "it holds %r" % named)
    tap = LogTap(rig.sock)
    rig.check("%s premise: mpv's log is tapped over its IPC" % label, tap.ok)
    # The relay's upstream count and pub's accepts, read together from
    # before the zap (Account).
    account = Account(rig)
    since = mark()
    zapped = rig.zap("pub", "C11 HLS control")
    plays = (zapped or {}).get("ok") is True and rig.playing()
    segments = wait_until(lambda: len(hits("pub", "/m/ts/", since)) >= 2, 6)
    up, acc = account.settle()
    lines = tap.stop()
    got = hits("pub", "", since)
    rig.check("%s: the zap to an all-public HLS channel was applied and time-pos moves" % label, plays,
              "got %s" % code(zapped))
    rig.check("%s: pub served at least 2 segment requests under /m/ts/" % label, segments,
              "%d: %s" % (len(got), ", ".join(e["method"] + " " + e["path"] for e in got[:4])))
    rig.check("%s: every connection pub accepted since the zap is one the relay made (relay upstream +%d, pub accepted +%d)"
              % (label, up, acc), up >= 0 and up == acc)
    with LOCK:
        others = [e for e in LOG if e["t"] >= since and e["server"] != "pub"]
    rig.check("%s: no other server logged a request since the zap" % label, not others,
              ", ".join(e["server"] + " " + e["path"] for e in others[:3]))
    curl = [line for line in lines if "libcurl" in line]
    refused_lines = [line for line in lines if "not on whitelist" in line]
    rig.check("%s: mpv's log since the zap names no libcurl and no protocol refused against the whitelist" % label,
              not curl and not refused_lines, "%d libcurl, %d whitelist line(s)" % (len(curl), len(refused_lines)))
    print("NOTE %s: mpv logged %d line(s) at v and above after the zap; %d name libcurl, %d a whitelist refusal"
          % (label, len(lines), len(curl), len(refused_lines)), flush=True)
    for line in (refused_lines[:3] + [l for l in curl if l not in refused_lines][:3]):
        print("NOTE %s log: %s" % (label, line[:300]), flush=True)
    print("NOTE %s: pub logged %d request(s) since the zap: %s"
          % (label, len(got), ", ".join(e["method"] + " " + e["path"] for e in got[:8])), flush=True)


def file_size(path: str) -> int:
    """R31: the size of `path` in bytes, -1 when there is none."""
    try:
        return os.stat(path).st_size
    except OSError:
        return -1


def advanced(rig: Rig, by: float, seconds: float) -> bool:
    """R31: time-pos moved forward by `by` seconds or more in all within
    `seconds`. Summed over its forward steps, because a live list's
    discontinuity can set time-pos back."""
    last, moved = None, 0.0
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        ok, value = rig.ipc("get_property", "time-pos")
        if ok and isinstance(value, (int, float)):
            if last is not None and 0 < value - last < 5:
                moved += value - last
            last = value
            if moved >= by:
                return True
        time.sleep(0.25)
    return False


def r31(rig: Rig) -> None:
    label = "R31 stream-record"
    folder = os.path.join(rig.work, "r31")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    first, second, control = (os.path.join(folder, name) for name in ("copy.ts", "runtime.ts", "control.ts"))
    conf = os.path.join(rig.home, ".config", "mpv", "mpv.conf")
    # A live channel: mpv starts a runtime `stream-record` at the END of
    # what it has cached (the recording spike's SF, docs/ARCHITECTURE-RECORDING.md
    # 2.1), so on a whole file already read a runtime set writes nothing and
    # (iii)'s premise would be empty; a live list keeps adding segments.
    channel = "LIVE public"
    try:
        # (i) The control: the same line, read by an mpv this rig starts
        # without the plugin's argv, writes a file.
        with open(conf, "w") as fh:
            fh.write("stream-record=%s\n" % control)
        done = run(["mpv", "--vo=null", "--ao=null", "--force-window=no", "--no-terminal", "--idle=no",
                    "--load-scripts=no", "--length=3", PUB + "/c1/real.ts"], timeout=30, env=rig.env())
        rig.check("%s control: mpv started without the plugin's argv, with the same mpv.conf, leaves a file at"
                  " the line's path" % label, done.returncode == 0 and file_size(control) > 0,
                  "exit %d, size %d" % (done.returncode, file_size(control)))
        # (ii) The plugin's player, the same line naming another path.
        with open(conf, "w") as fh:
            fh.write("stream-record=%s\n" % first)
        reply = rig.start("pub", channel)
        rig.check("%s: the helper's start with the mpv.conf line plays" % label, first_state(reply) == "playing",
                  "got %s/%s" % (code(reply), first_state(reply)))
        rig.check("%s: time-pos moves" % label, rig.playing())
        ok, value = rig.ipc("get_property", "stream-record")
        rig.check("%s: stream-record reads empty on the plugin's player" % label, ok and value == "",
                  "ok %s, %s" % (ok, "a path" if value else repr(value)))
        moved = advanced(rig, 2.0, 10.0)
        time.sleep(1.0)
        rig.check("%s: no file at the mpv.conf line's path after 2 s of picture" % label,
                  moved and not os.path.lexists(first), "moved %s, size %d" % (moved, file_size(first)))
        # (iii) Another client sets it at runtime: the sink is live in this
        # player, and the helper's next load clears it.
        written, _ = rig.ipc("set_property", "stream-record", second)
        grew = wait_until(lambda: file_size(second) > 0, 6)
        rig.check("%s premise: another client's runtime set makes the plugin's player write a file" % label,
                  written and grew, "set %s, size %d" % (written, file_size(second)))
        reply = rig.zap("pub", channel)
        rig.check("%s: the helper's play after it loads" % label, (reply or {}).get("ok") is True,
                  "got %s" % code(reply or {}))
        ok, value = rig.ipc("get_property", "stream-record")
        rig.check("%s: the helper's play cleared stream-record before its load" % label, ok and value == "",
                  "ok %s, %s" % (ok, "a path" if value else repr(value)))
        moving = rig.playing()
        before = file_size(second)
        still = advanced(rig, 6.0, 20.0)
        after = file_size(second)
        rig.check("%s: the runtime file stands still while the picture moves after the load" % label,
                  moving and still and before == after, "moving %s %s, size %d then %d" % (moving, still, before, after))
    finally:
        rig.stop()
        if os.path.lexists(conf):
            os.unlink(conf)


R32_PROP = "demuxer-cache-unlink-files"
# mpv answers the choice `no` as JSON false over IPC (MEASURED on mpv 0.42.0
# by this case's first run); `immediate` and `whendone` as strings.
R32_NO = ("no", False)


def cache_files(folder: str) -> list[str]:
    """R32: the names in `folder` (the arm's demuxer-cache-dir), [] when
    there is none or it cannot be read."""
    try:
        return sorted(os.listdir(folder))
    except OSError:
        return []


def none_while(rig: Rig, folder: str, by: float, seconds: float) -> tuple[bool, list[str]]:
    """R32: (whether time-pos moved forward `by` seconds within `seconds`,
    every name seen in `folder` meanwhile), the folder read at each step."""
    last, moved, seen = None, 0.0, set()
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        seen.update(cache_files(folder))
        ok, value = rig.ipc("get_property", "time-pos")
        if ok and isinstance(value, (int, float)):
            if last is not None and 0 < value - last < 5:
                moved += value - last
            last = value
            if moved >= by:
                break
        time.sleep(0.1)
    seen.update(cache_files(folder))
    return moved >= by, sorted(seen)


def r32_conf(conf: str, folder: str) -> None:
    os.makedirs(folder, mode=0o700, exist_ok=True)
    with open(conf, "w") as fh:
        fh.write("cache-on-disk=yes\ndemuxer-cache-dir=%s\n%s=no\n" % (folder, R32_PROP))


def r32(rig: Rig) -> None:
    label = "R32 disk cache file"
    base = os.path.join(rig.work, "r32")
    folders = {arm: os.path.join(base, arm) for arm in ("control", "premise", "start", "zap")}
    conf = os.path.join(rig.home, ".config", "mpv", "mpv.conf")
    stream = PUB + "/c1/real.ts"
    channel = "LIVE public"
    try:
        # (i) The control: the mpv.conf lines, read by an mpv this rig
        # starts without the plugin's argv, leave the cache file behind.
        r32_conf(conf, folders["control"])
        done = run(["mpv", "--vo=null", "--ao=null", "--force-window=no", "--no-terminal", "--idle=no",
                    "--load-scripts=no", "--length=3", stream], timeout=30, env=rig.env())
        left = cache_files(folders["control"])
        size = sum(file_size(os.path.join(folders["control"], n)) for n in left)
        rig.check("%s control: mpv started without the plugin's argv, with the same mpv.conf, leaves a cache"
                  " file in its folder after it exits" % label, done.returncode == 0 and len(left) >= 1 and size > 0,
                  "exit %d, %d file(s), %d bytes" % (done.returncode, len(left), size))
        # (ii) The runtime premise: the launch pin alone does not hold the
        # next file once another client has set the property.
        r32_conf(conf, folders["premise"])
        os.makedirs(os.path.dirname(rig.sock), mode=0o700, exist_ok=True)
        proc = subprocess.Popen(["mpv", "--vo=null", "--ao=null", "--force-window=no", "--no-terminal", "--idle=yes",
                                 "--load-scripts=no", "--input-ipc-server=" + rig.sock,
                                 "--%s=immediate" % R32_PROP],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=rig.env(), preexec_fn=no_core)
        try:
            up = wait_until(lambda: rig.ipc("get_property", R32_PROP)[0], 10)
            rig.note_players()
            _, launched = rig.ipc("get_property", R32_PROP)
            written, _ = rig.ipc("set_property", R32_PROP, "no")
            _, set_to = rig.ipc("get_property", R32_PROP)
            loaded, _ = rig.ipc("loadfile", stream)
            moved = advanced(rig, 2.0, 15.0)
            rig.ipc("quit")
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                pass
        finally:
            # This run's own child, still unreaped, signalled through a
            # pidfd (the rig's teardown would also find it by its socket).
            if proc.poll() is None:
                fd = os.pidfd_open(proc.pid)
                try:
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
                finally:
                    os.close(fd)
                proc.wait(timeout=10)
        left = cache_files(folders["premise"])
        rig.check("%s premise: an mpv launched with the pin, the property set to no at runtime by another client,"
                  " leaves a cache file for the file it then loads" % label,
                  up and launched == "immediate" and written and set_to in R32_NO and loaded and moved and len(left) >= 1,
                  "up %s, launched %r, set %s, reads %r, loaded %s, moved %s, %d file(s)"
                  % (up, launched, written, set_to, loaded, moved, len(left)))
        # (iii) The plugin's player started with the mpv.conf lines.
        r32_conf(conf, folders["start"])
        reply = rig.start("pub", channel)
        rig.check("%s: the helper's start with the mpv.conf lines plays" % label, first_state(reply) == "playing",
                  "got %s/%s" % (code(reply), first_state(reply)))
        ok, value = rig.ipc("get_property", R32_PROP)
        rig.check("%s: %s reads immediate on the plugin's player" % (label, R32_PROP), ok and value == "immediate",
                  "ok %s, %r" % (ok, value))
        moved, seen = none_while(rig, folders["start"], 2.0, 15.0)
        rig.check("%s: no cache file in the folder while the picture moves 2 s" % label, moved and not seen,
                  "moved %s, %d name(s) seen" % (moved, len(seen)))
        rig.stop()
        left = cache_files(folders["start"])
        rig.check("%s: no cache file in the folder after `player stop`" % label, not left,
                  "%d file(s)" % len(left))
        # (iv) Another client sets it on the plugin's player; the helper's
        # next load sets it back first.
        r32_conf(conf, folders["zap"])
        reply = rig.start("pub", channel)
        started = first_state(reply) == "playing"
        written, _ = rig.ipc("set_property", R32_PROP, "no")
        _, set_to = rig.ipc("get_property", R32_PROP)
        rig.check("%s premise: another client sets %s to no on the plugin's player" % (label, R32_PROP),
                  started and written and set_to in R32_NO, "started %s, set %s, reads %r" % (started, written, set_to))
        # Observed, not required by the pin: the file already playing made
        # its cache with `immediate`, so a set during it keeps nothing of it.
        moved, seen = none_while(rig, folders["zap"], 2.0, 15.0)
        rig.check("%s: another client's set during a file keeps no cache file of that file" % label,
                  moved and not seen, "moved %s, %d name(s) seen" % (moved, len(seen)))
        reply = rig.zap("pub", channel)
        rig.check("%s: the helper's play after it loads" % label, (reply or {}).get("ok") is True,
                  "got %s" % code(reply or {}))
        ok, value = rig.ipc("get_property", R32_PROP)
        rig.check("%s: the helper's play set %s back to immediate before its load" % (label, R32_PROP),
                  ok and value == "immediate", "ok %s, %r" % (ok, value))
        moved, seen = none_while(rig, folders["zap"], 2.0, 15.0)
        rig.check("%s: no cache file in the folder while the picture moves 2 s after the load" % label,
                  moved and not seen, "moved %s, %d name(s) seen" % (moved, len(seen)))
        rig.stop()
        left = cache_files(folders["zap"])
        rig.check("%s: no cache file in the folder after `player stop`" % label, not left,
                  "%d file(s)" % len(left))
    finally:
        rig.stop()
        if os.path.lexists(conf):
            os.unlink(conf)

if __name__ == "__main__":
    sys.exit(main())
