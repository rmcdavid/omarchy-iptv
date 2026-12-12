"""D-SINK-126 (found 2026-12-11 by F-GATE-37's round 2; fixed 2026-12-12, the
lead's calls J29 to J31 under the owner's standing authority of 2026-11-09):
a loopback playlist's port is held with its transport.

A playlist fetched from this machine's loopback (a relay such as Threadfin or
xTeVe) may name a channel on this machine only at the playlist's own port
(D-SINK-57: any other port of this machine is some other service). The rule
compared the port NUMBER alone, and a number is two services, one per
transport: `srt://127.0.0.1:<the relay's TCP port>` passed, and the player
then sent SRT caller handshakes to whatever listens on UDP at that number.
Now such a channel passes only when its scheme connects to that port over
TCP, the transport the playlist's own server listens on, and every admitted
scheme has its transport in ONE table (STREAM_SCHEME_TRANSPORTS).

How this module observes it. The shipping functions are called (rule 12):
_class_refusal and _host_refusal over a matrix, parse_m3u and the `playlist`
verb for the parse, player_target over caches as the parse writes them for
play time, and the play-time lookup with a resolver whose answers each test
states. NOTHING HERE ASKS A REAL RESOLVER: the helper is loaded without the
suite's stand-in and every lookup is a Resolver's. The verb runs as a
subprocess against a server of this test on 127.0.0.1, or over a file.
Nothing starts a player: tests/relay_rig.py's R29 is the check at the sink.

Each expected answer is written out here from the rule (the schemes that
connect over TCP are listed, never read from the table under test).
"""
import json
import os
import pathlib
import socket
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper_loader import load_helper
# Helpers alone, no test case: nothing of that module runs here.
from test_destinations import LoggingServer, run_helper

helper = load_helper(stream_lookup=None)

# The rule's own two lists, written out: what connects to a URL's port over
# TCP, and what sends datagrams to it.
TCP = ("http", "https", "mms", "mmsh", "rtmp", "rtmps", "rtsp")
UDP = ("rtp", "srt", "udp")
PORT = 34400
NAME = "svc.qqqqqq.test"
OWN_NAME = "relay.qqqqqq.test"

# This machine, in every class and spelling the host rule reads as it: a
# loopback literal (v4, another address of 127/8, v6, v4-mapped), the
# unspecified literals a connect reaches this machine through (rc-p1c), and
# a localhost name.
HERE = ("127.0.0.1", "127.1.2.3", "::1", "::ffff:127.0.0.1", "0.0.0.0", "::", "localhost")
PORTS = (PORT, 631, None)

PORT_ONE = "1 entry skipped: a stream address on this machine that is not the playlist's own server"
PORT_MANY = "%d entries skipped: stream addresses on this machine that are not the playlist's own server"


def sources():
    """playlist_source's own records, by what the playlist is."""
    make = helper.playlist_source
    return {
        # A relay on this machine: fetched from loopback, ended there.
        "loopback": make("http", "http://127.0.0.1:%d/list.m3u" % PORT, "loopback", "loopback"),
        # The same, whose fetch was redirected to a public host: still a
        # loopback source (its first hop), no longer a local one.
        "loopback-off": make("http", "http://127.0.0.1:%d/list.m3u" % PORT, "global", "loopback"),
        # A name whose fetch connected to loopback.
        "loopback-name": make("http", "http://%s:%d/m3u" % (OWN_NAME, PORT), "loopback", "loopback"),
        "loopback-name-off": make("http", "http://%s:%d/m3u" % (OWN_NAME, PORT), "global", "loopback"),
        "lan": make("http", "http://192.168.1.5/list.m3u", "private", "private"),
        "file": make("file", "/nonexistent/list.m3u"),
        "remote": make("http", "http://prov.example.test/list.m3u", "global", "global"),
    }


def answer(address, port=80):
    """One getaddrinfo entry for `address`."""
    if ":" in address:
        return (socket.AF_INET6, socket.SOCK_STREAM, 6, "", (address, port, 0, 0))
    return (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))


class Resolver:
    """stream_resolve's stand-in (tests/test_stream_lookup.py's shape):
    `answers` maps a name to the addresses it answers; a name it was not
    told about is an AssertionError, which the shipping code does not
    catch, so a lookup a test did not expect is red."""

    def __init__(self, answers):
        self.answers = answers
        self.asked = []

    def __call__(self, name, port):
        self.asked.append((name, port))
        if name not in self.answers:
            raise AssertionError("unexpected lookup of %r" % (name,))
        return [answer(a, port) for a in self.answers[name]]


def resolving(answers):
    resolver = Resolver(answers)
    return resolver, mock.patch.object(helper, "stream_resolve", resolver)


class TransportTableTest(unittest.TestCase):
    """The one table: every scheme the gate admits is in it, nothing else
    is, and each says what it connects over."""

    def test_the_table_holds_exactly_the_admitted_schemes(self):
        """J29: a scheme admitted later must be classified before the gate
        is green -- the table's keys are STREAM_SCHEMES, no more, no fewer."""
        self.assertEqual(sorted(helper.STREAM_SCHEME_TRANSPORTS), sorted(helper.STREAM_SCHEMES))
        self.assertEqual(sorted(set(helper.STREAM_SCHEME_TRANSPORTS.values())), ["tcp", "udp"])

    def test_each_scheme_says_what_it_connects_over(self):
        self.assertEqual({scheme: helper.STREAM_SCHEME_TRANSPORTS.get(scheme) for scheme in TCP + UDP},
                         dict([(scheme, "tcp") for scheme in TCP] + [(scheme, "udp") for scheme in UDP]))
        # This module's two lists are the whole of what the gate admits, so
        # no scheme rides the matrix below unlisted.
        self.assertEqual(sorted(TCP + UDP), sorted(helper.STREAM_SCHEMES))

    def test_the_multicast_only_schemes_are_unchanged(self):
        self.assertEqual(tuple(helper.MULTICAST_ONLY_SCHEMES), ("udp", "rtp"))
        self.assertEqual([helper.STREAM_SCHEME_TRANSPORTS.get(scheme) for scheme in helper.MULTICAST_ONLY_SCHEMES],
                         ["udp", "udp"])


class HostRuleMatrixTest(unittest.TestCase):
    """_host_refusal and _class_refusal by call: every admitted scheme, this
    machine in every spelling, the playlist's port, another and none, from
    every kind of playlist."""

    def rows(self, source_name):
        source = sources()[source_name]
        for scheme in sorted(helper.STREAM_SCHEMES):
            for host in HERE:
                for port in PORTS:
                    yield scheme, host, port, helper._host_refusal(host, scheme, source, port)

    def test_a_loopback_source_passes_this_machine_only_on_its_port_over_tcp(self):
        got = [(s, h, p, r) for s, h, p, r in self.rows("loopback")]
        want = [(s, h, p, "" if p == PORT and s in TCP else "port") for s, h, p, _ in got]
        self.assertEqual(got, want)
        self.assertEqual(len(got), len(TCP + UDP) * len(HERE) * len(PORTS))

    def test_a_loopback_source_named_by_a_name_is_held_the_same_way(self):
        got = [(s, h, p, r) for s, h, p, r in self.rows("loopback-name")]
        self.assertEqual(got, [(s, h, p, "" if p == PORT and s in TCP else "port") for s, h, p, _ in got])

    def test_a_loopback_source_that_ended_on_a_public_host_keeps_only_its_own_tcp_port(self):
        """Its fetch was redirected off this machine, so it is no local
        source: only its own host AND port is the playlist's own
        (own_host_match), and that exception is the same port rule, so it
        holds the transport too. Every other address of this machine is
        refused as any public playlist's is."""
        got = [(s, h, p, r) for s, h, p, r in self.rows("loopback-off")]
        want = [(s, h, p, ("" if s in TCP else "port") if (h, p) == ("127.0.0.1", PORT) else "local")
                for s, h, p, _ in got]
        self.assertEqual(got, want)

    def test_a_file_and_a_lan_playlist_name_any_address_of_this_machine(self):
        """J31's controls: neither is held to the rule. A playlist FILE is
        the user's own, and a LAN playlist's channels on this machine stay
        as D-SINK-41 left them (ARCHITECTURE.md section 6)."""
        for name in ("file", "lan"):
            with self.subTest(source=name):
                self.assertEqual(sorted(set(r for _, _, _, r in self.rows(name))), [""])

    def test_a_public_playlist_is_refused_this_machine_whatever_the_scheme(self):
        self.assertEqual(sorted(set(r for _, _, _, r in self.rows("remote"))), ["local"])

    def test_one_address_a_name_answered_meets_the_same_rule(self):
        """_class_refusal as the play-time lookup and the relay ask it: the
        class of ONE address a name answered, with the name as the host."""
        all_sources = sources()
        for kind in ("loopback", "unspecified"):
            for scheme in sorted(helper.STREAM_SCHEMES):
                for port in PORTS:
                    here = "" if port == PORT and scheme in TCP else "port"
                    cases = (("loopback", NAME, here), ("loopback-name", OWN_NAME, here),
                             ("loopback-name", NAME, here), ("lan", NAME, ""), ("file", NAME, ""),
                             ("remote", NAME, "local"), ("loopback-off", NAME, "local"))
                    for source_name, host, want in cases:
                        with self.subTest(kind=kind, scheme=scheme, port=port, source=source_name, host=host):
                            self.assertEqual(
                                helper._class_refusal(kind, host, scheme, all_sources[source_name], port), want)

    def test_the_lan_and_the_internet_stay_as_they_were_for_a_loopback_source(self):
        """J31's control: a relay passing an HDHomeRun or a TVHeadend stream
        through keeps working, on any port, over any transport."""
        source = sources()["loopback"]
        for scheme in sorted(helper.STREAM_SCHEMES):
            for host in ("192.168.1.20", "10.0.0.5", "8.8.8.8", "stream.example.test"):
                for port in PORTS:
                    with self.subTest(scheme=scheme, host=host, port=port):
                        self.assertEqual(helper._host_refusal(host, scheme, source, port), "")
        # And a multicast group on the two multicast-only schemes.
        self.assertEqual([helper._host_refusal("239.1.1.1", scheme, source, 1234) for scheme in ("udp", "rtp")],
                         ["", ""])

    def test_a_scheme_the_table_does_not_hold_is_not_the_playlists_own_server(self):
        """Fail closed: the gate admits no scheme outside the table, and the
        rule would not pass one that reached it."""
        source = sources()["loopback"]
        self.assertEqual([helper._host_refusal("127.0.0.1", scheme, source, PORT) for scheme in ("", "tcp", "quic")],
                         ["port", "port", "port"])


LIST_HEAD = "#EXTM3U\n"


def listing(entries):
    return LIST_HEAD + "".join("#EXTINF:-1,%s\n%s\n" % entry for entry in entries)


# What a relay's playlist could list on this machine at its own port number,
# over UDP: refused. `{port}` is the playlist's.
REFUSED_HERE = (
    ("Srt", "srt://127.0.0.1:{port}"),
    ("Srt caller", "srt://127.0.0.1:{port}?mode=caller"),
    ("Srt six", "srt://[::1]:{port}"),
    ("Srt zero", "srt://0.0.0.0:{port}"),
    ("Srt localhost", "srt://localhost:{port}"),
)
# And what it may: the same port over TCP (the playlist's own server), and
# the LAN and the internet over anything.
KEPT = (
    ("Http", "http://127.0.0.1:{port}/stream/1"),
    ("Https", "https://127.0.0.1:{port}/stream/2"),
    ("Rtmp", "rtmp://127.0.0.1:{port}/app/3"),
    ("Rtmps", "rtmps://127.0.0.1:{port}/app/4"),
    ("Rtsp", "rtsp://127.0.0.1:{port}/live/5"),
    ("Mms", "mms://127.0.0.1:{port}/6"),
    ("Mmsh", "mmsh://127.0.0.1:{port}/7"),
    ("Lan srt", "srt://192.168.1.20:9000"),
    ("Lan srt same number", "srt://192.168.1.20:{port}"),
    ("Public srt", "srt://stream.example.test:{port}"),
    ("Group", "udp://@239.1.1.1:1234"),
)


def entries(rows, port=PORT):
    return [(name, url.format(port=port)) for name, url in rows]


class ParseTest(unittest.TestCase):
    """The shipping parse: the entry is skipped and counted."""

    def test_a_loopback_playlists_udp_channel_on_its_own_port_is_skipped_and_counted(self):
        result = helper.parse_m3u(listing(entries(REFUSED_HERE + KEPT)), sources()["loopback"])
        self.assertEqual([c["name"] for c in result["channels"]], [name for name, _ in KEPT])
        self.assertIn(PORT_MANY % len(REFUSED_HERE), result["warnings"])

    def test_one_skipped_entry_reads_as_one(self):
        result = helper.parse_m3u(listing(entries(REFUSED_HERE[:1] + KEPT[:1])), sources()["loopback"])
        self.assertEqual([c["name"] for c in result["channels"]], ["Http"])
        self.assertEqual([w for w in result["warnings"] if "skipped" in w], [PORT_ONE])

    def test_it_is_counted_with_another_port_as_one_class(self):
        """J30: to the user it is one class, an address on this machine
        that is not the playlist's own server, with D-SINK-57's counter."""
        rows = entries(REFUSED_HERE[:2]) + [("Cups", "http://127.0.0.1:631/admin"), ("Bare", "srt://127.0.0.1")]
        result = helper.parse_m3u(listing(rows + entries(KEPT[:1])), sources()["loopback"])
        self.assertEqual([c["name"] for c in result["channels"]], ["Http"])
        self.assertEqual([w for w in result["warnings"] if "skipped" in w], [PORT_MANY % 4])

    def test_a_file_and_a_lan_playlist_keep_every_entry(self):
        for name in ("file", "lan"):
            with self.subTest(source=name):
                result = helper.parse_m3u(listing(entries(REFUSED_HERE + KEPT)), sources()[name])
                self.assertEqual([c["name"] for c in result["channels"]], [n for n, _ in REFUSED_HERE + KEPT])
                self.assertEqual([w for w in result["warnings"] if "skipped" in w], [])

    def test_a_public_playlist_counts_them_as_local_addresses_as_before(self):
        result = helper.parse_m3u(listing(entries(REFUSED_HERE)), sources()["remote"])
        self.assertEqual(result["channels"], [])
        self.assertEqual([w for w in result["warnings"] if "skipped" in w],
                         ["%d entries skipped: stream addresses on this machine or a local network, from a playlist "
                          "that is not" % len(REFUSED_HERE)])


class PlaylistVerbTest(unittest.TestCase):
    """The shipping `playlist` verb as the service runs it, against a
    server of this test on 127.0.0.1, and over a file."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.cache = str(self.root / "cache")

    def run_verb(self, url):
        return run_helper(["playlist", "--cache-dir", self.cache, "--timeout", "5"],
                          {helper.URL_ENV: url, "OMARCHY_IPTV_ORIGIN": "user"})

    def cached(self):
        return json.loads((pathlib.Path(self.cache) / "channels.json").read_text(encoding="utf-8"))

    def test_a_relay_on_loopback_cannot_list_an_srt_channel_on_its_own_port_number(self):
        server = LoggingServer({})
        self.addCleanup(server.close)
        rows = entries(REFUSED_HERE + KEPT, server.port)
        server.routes["/list.m3u"] = (200, (), listing(rows).encode())
        code, status, err = self.run_verb(server.url("/list.m3u"))
        self.assertEqual((code, status["ok"], status["channelCount"]), (0, True, len(KEPT)), err)
        document = self.cached()
        self.assertEqual((document["sourceClass"], document["sourceLocal"], document["sourcePort"]),
                         ("loopback", True, server.port))
        self.assertEqual([c["name"] for c in document["channels"]], [name for name, _ in KEPT])
        self.assertEqual([w for w in status["warnings"] if "skipped" in w], [PORT_MANY % len(REFUSED_HERE)])
        # The server was asked for its list and nothing else: the parse
        # connects to no channel.
        self.assertEqual(server.seen, [("/list.m3u", None)])

    def test_a_playlist_file_still_lists_one(self):
        path = self.root / "list.m3u"
        path.write_text(listing(entries(REFUSED_HERE + KEPT)), encoding="utf-8")
        code, status, err = self.run_verb("file://" + str(path))
        self.assertEqual((code, status["ok"], status["channelCount"]), (0, True, len(REFUSED_HERE + KEPT)), err)
        self.assertEqual([w for w in status["warnings"] if "skipped" in w], [])
        self.assertEqual(self.cached()["sourceLocal"], True)


RELAY = {"sourceHost": "127.0.0.1", "sourceClass": "loopback", "sourceLocal": True, "sourcePort": PORT}
RELAY_OFF = {"sourceHost": "127.0.0.1", "sourceClass": "loopback", "sourceLocal": False, "sourcePort": PORT}
RELAY_NAME = {"sourceHost": OWN_NAME, "sourceClass": "loopback", "sourceLocal": True, "sourcePort": PORT}
RELAY_NAME_OFF = {"sourceHost": OWN_NAME, "sourceClass": "loopback", "sourceLocal": False, "sourcePort": PORT}
LAN = {"sourceHost": "192.168.1.5", "sourceClass": "private", "sourceLocal": True, "sourcePort": 80}
FILE = {"sourceHost": "local file"}
REMOTE = {"sourceHost": "prov.example.test", "sourceClass": "global", "sourceLocal": False, "sourcePort": 80}


class PlayTimeTest(unittest.TestCase):
    """player_target, the play-time gate, over a cache that still holds the
    channel: one written before the rule, which the parse never judged."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.count = 0

    def outcomes(self, source, urls, answers=None):
        """[(code, message) or ("played", url)] for each of `urls` from a
        playlist the cache records as `source`, and the resolver."""
        self.count += 1
        directory = pathlib.Path(self.root) / ("c%d" % self.count)
        directory.mkdir(mode=0o700)
        rows = [{"id": "e%d" % i, "name": "E%d" % i, "group": "G", "url": url} for i, url in enumerate(urls)]
        (directory / "channels.json").write_text(json.dumps(dict({"version": 1, "channels": rows}, **source)),
                                                 encoding="utf-8")
        resolver, patch = resolving(answers or {})
        got = []
        with patch:
            for row in rows:
                try:
                    got.append(("played", helper.player_target(row["id"], "", str(directory))["url"]))
                except helper.HelperError as error:
                    got.append((error.code, error.message))
        return got, resolver

    def literal(self, count=1):
        return [("local_address", helper.STREAM_LITERAL_REFUSAL)] * count

    def resolved(self, count=1):
        return [("local_address", helper.STREAM_RESOLVED_REFUSAL)] * count

    def test_a_cached_udp_channel_on_the_relays_own_port_is_refused_naming_no_host(self):
        urls = [url for _, url in entries(REFUSED_HERE)]
        got, resolver = self.outcomes(RELAY, urls)
        self.assertEqual(got, self.literal(len(urls)))
        self.assertEqual(resolver.asked, [])
        for word in ("127.0.0.1", "localhost", str(PORT), "srt"):
            self.assertNotIn(word, helper.STREAM_LITERAL_REFUSAL)

    def test_the_relays_own_port_over_tcp_and_the_lan_still_play(self):
        """J31's controls, from the cache: http, https, rtmp, rtmps, rtsp,
        mms and mmsh on the playlist's own port, and its channels on the
        LAN and a multicast group."""
        urls = [url for name, url in entries(KEPT) if name != "Public srt"]
        got, resolver = self.outcomes(RELAY, urls)
        self.assertEqual(got, [("played", url) for url in urls])
        self.assertEqual(resolver.asked, [])

    def test_a_loopback_source_that_ended_on_a_public_host_is_held_the_same_way(self):
        """Its own host and port is the one address of this machine such a
        source may name (own_host_match), and it holds the transport."""
        got, _ = self.outcomes(RELAY_OFF, ["srt://127.0.0.1:%d" % PORT, "http://127.0.0.1:%d/s" % PORT,
                                           "rtsp://127.0.0.1:%d/s" % PORT])
        self.assertEqual(got, self.literal() + [("played", "http://127.0.0.1:%d/s" % PORT),
                                                ("played", "rtsp://127.0.0.1:%d/s" % PORT)])

    def test_a_scheme_written_in_capitals_is_judged_as_the_scheme_it_is(self):
        """The settle of the round's recheck (the lead's call J34). A cache
        keeps an address as written and a scheme in capitals plays
        (D-PLY-110), so play time reads the scheme lowered, as the parse
        does: a relay's channel on its own port over TCP still plays from
        the cache -- handed on with its scheme in lower case and the rest
        byte for byte -- and its UDP twin is still refused. A scheme the
        table does not hold is refused, so a rule that read the scheme as
        written would refuse the first; no test said so until this one."""
        tcp = [("HTTP://127.0.0.1:%d/Stream/1?Q=A" % PORT, "http://127.0.0.1:%d/Stream/1?Q=A" % PORT),
               ("Https://127.0.0.1:%d/stream/2" % PORT, "https://127.0.0.1:%d/stream/2" % PORT),
               ("RTSP://127.0.0.1:%d/live/5" % PORT, "rtsp://127.0.0.1:%d/live/5" % PORT),
               ("RtMp://127.0.0.1:%d/app/3" % PORT, "rtmp://127.0.0.1:%d/app/3" % PORT)]
        udp = ["SRT://127.0.0.1:%d" % PORT, "Srt://127.0.0.1:%d?mode=caller" % PORT]
        for source in (RELAY, RELAY_OFF):
            with self.subTest(local=source["sourceLocal"]):
                got, resolver = self.outcomes(source, [written for written, _ in tcp] + udp)
                self.assertEqual(got, [("played", handed) for _, handed in tcp] + self.literal(len(udp)))
                self.assertEqual(resolver.asked, [])
        # And through the lookup, for a name that answers this machine.
        got, resolver = self.outcomes(RELAY, ["HTTP://%s:%d/live/1.ts" % (NAME, PORT), "SRT://%s:%d" % (NAME, PORT)],
                                      {NAME: ["127.0.0.1"]})
        self.assertEqual(got, [("played", "http://%s:%d/live/1.ts" % (NAME, PORT))] + self.resolved())
        self.assertEqual(resolver.asked, [(NAME, PORT)] * 2)

    def test_a_file_and_a_lan_playlists_cache_plays_it(self):
        urls = [url for _, url in entries(REFUSED_HERE)]
        for source in (FILE, LAN):
            with self.subTest(source=source["sourceHost"]):
                got, resolver = self.outcomes(source, urls)
                self.assertEqual(got, [("played", url) for url in urls])
                self.assertEqual(resolver.asked, [])

    def test_a_typed_address_is_the_users_own(self):
        """J31's control: a `--url` a human typed has no playlist, so no
        port rule: every refused form above is handed on."""
        for _, url in entries(REFUSED_HERE):
            with self.subTest(url=url):
                target = helper.player_target("", url, "/nonexistent")
                self.assertEqual((target["url"], target["relay"].get("origin")), (url, helper.ORIGIN_USER))

    def test_a_public_playlists_cache_refuses_it_as_before(self):
        got, _ = self.outcomes(REMOTE, ["srt://127.0.0.1:%d" % PORT, "srt://127.0.0.1:80"])
        self.assertEqual(got, self.literal(2))

    # The play-time lookup's per-answer rule: a NAME that answers this
    # machine. Every answer is this module's own; nothing asks a resolver.

    def test_a_name_that_answers_this_machine_is_held_to_the_port_and_its_transport(self):
        urls = ["srt://%s:%d" % (NAME, PORT), "http://%s:%d/live/1.ts" % (NAME, PORT),
                "rtsp://%s:%d/live/2" % (NAME, PORT), "rtmp://%s:%d/app/3" % (NAME, PORT),
                "https://%s:%d/live/4.m3u8" % (NAME, PORT), "srt://%s:%d?mode=caller" % (NAME, PORT)]
        for found in (["127.0.0.1"], ["::1"], ["0.0.0.0"], ["::"], ["192.168.1.10", "127.0.0.1"],
                      ["127.0.0.1", "192.168.1.10"]):
            with self.subTest(found=found):
                got, resolver = self.outcomes(RELAY, urls, {NAME: found})
                self.assertEqual(got, self.resolved() + [("played", url) for url in urls[1:5]] + self.resolved())
                self.assertEqual(resolver.asked, [(NAME, PORT)] * len(urls))
        self.assertNotIn(NAME, helper.STREAM_RESOLVED_REFUSAL)

    def test_a_name_that_answers_the_lan_plays_over_any_transport(self):
        """J31's control: the port and its transport are this machine's
        rule. A relay's channel whose name answers the LAN plays on the
        relay's port number and on any other, over UDP and over TCP."""
        urls = ["srt://%s:%d" % (NAME, PORT), "http://%s:%d/live/1.ts" % (NAME, PORT),
                "srt://%s:9000" % NAME, "http://%s:9000/live/1.ts" % NAME]
        got, _ = self.outcomes(RELAY, urls, {NAME: ["192.168.1.10"]})
        self.assertEqual(got, [("played", url) for url in urls])

    def test_the_relays_own_name_is_held_the_same_way(self):
        """The playlist's own host by NAME, answering this machine: a local
        relay's (the port rule) and one whose fetch ended on a public host
        (the own-host exception, which answers in the class the fetch
        connected to). rtsp and srt from the second are handed the address
        the lookup judged (D-SINK-102's pin), so its rtsp reads pinned."""
        srt, http = "srt://%s:%d" % (OWN_NAME, PORT), "http://%s:%d/live/1.ts" % (OWN_NAME, PORT)
        got, resolver = self.outcomes(RELAY_NAME, [srt, http], {OWN_NAME: ["127.0.0.1"]})
        self.assertEqual(got, self.resolved() + [("played", http)])
        self.assertEqual(resolver.asked, [(OWN_NAME, PORT)] * 2)
        rtsp = "rtsp://%s:%d/live/2" % (OWN_NAME, PORT)
        got, _ = self.outcomes(RELAY_NAME_OFF, [srt, http, rtsp], {OWN_NAME: ["127.0.0.1"]})
        self.assertEqual(got, self.resolved() + [("played", http), ("played", "rtsp://127.0.0.1:%d/live/2" % PORT)])

    def test_a_file_or_a_lan_playlists_name_is_never_asked(self):
        urls = ["srt://%s:%d" % (NAME, PORT)]
        for source in (FILE, LAN):
            with self.subTest(source=source["sourceHost"]):
                got, resolver = self.outcomes(source, urls)
                self.assertEqual((got, resolver.asked), ([("played", urls[0])], []))


class AnswerRefusalTest(unittest.TestCase):
    """stream_answer_refusal and the lookup by call, and the relay's own
    judgment of a connection, which hands the function the scheme of the
    connection it proxies: `http` or `https`, both over TCP."""

    def test_one_answer_is_held_to_the_transport_where_the_port_is_the_rule(self):
        relay, off = helper.cached_source(RELAY), helper.cached_source(RELAY_NAME_OFF)
        lan, local_file = helper.cached_source(LAN), helper.cached_source(FILE)
        for scheme in sorted(helper.STREAM_SCHEMES):
            here = "" if scheme in TCP else "port"
            cases = [
                ("loopback", NAME, PORT, relay, here), ("unspecified", NAME, PORT, relay, here),
                ("loopback", NAME, 631, relay, "port"), ("loopback", NAME, None, relay, "port"),
                ("private", NAME, PORT, relay, ""), ("global", NAME, PORT, relay, ""),
                # The own host of a loopback source that is not local, in
                # the class its fetch connected to.
                ("loopback", OWN_NAME, PORT, off, here), ("loopback", OWN_NAME, 631, off, "local"),
                ("global", OWN_NAME, PORT, off, ""), ("private", OWN_NAME, PORT, off, "local"),
                ("loopback", NAME, PORT, lan, ""), ("loopback", NAME, PORT, local_file, ""),
            ]
            for kind, host, port, source, want in cases:
                with self.subTest(scheme=scheme, kind=kind, host=host, port=port, source=source):
                    self.assertEqual(helper.stream_answer_refusal(kind, host, port, scheme, source), want)

    def test_the_lookup_hands_the_judgment_the_channels_own_scheme(self):
        """Every admitted scheme a name can carry, each looked up through
        the shipping lookup with one loopback answer: the verdict is the
        scheme's own, so the lookup hands the per-answer rule the scheme it
        read off the address and no other."""
        relay = helper.cached_source(RELAY)
        got = {}
        for scheme in sorted(helper.STREAM_SCHEMES):
            resolver, patch = resolving({NAME: ["127.0.0.1"]})
            with patch:
                got[scheme] = helper.stream_lookup_refusal("%s://%s:%d/x" % (scheme, NAME, PORT), relay)
            self.assertEqual(resolver.asked, [(NAME, PORT)])
        self.assertEqual(got, dict([(scheme, "") for scheme in TCP] + [(scheme, "port") for scheme in UDP]))

    def test_the_relay_judges_a_connection_as_tcp_on_the_playlists_own_port(self):
        """J31: the relay's per-connection judgment (StreamPolicy.permits)
        hands stream_answer_refusal `http` for a request and `https` for a
        CONNECT, the scheme of the connection it proxies and never the
        channel's, and both connect over TCP: a loopback source's load may
        reach this machine at the playlist's own port, and no other."""
        record = helper.relay_policy_record(dict(helper.cached_source(RELAY), origin=helper.ORIGIN_PLAYLIST))
        self.assertIsNotNone(record)
        entry = helper.RelayToken("t", record)
        for scheme in ("http", "https"):
            policy = helper.StreamPolicy(entry, scheme)
            with self.subTest(scheme=scheme):
                self.assertEqual([policy.permits("127.0.0.1", "loopback", False, PORT),
                                  policy.permits(NAME, "loopback", False, PORT),
                                  policy.permits("127.0.0.1", "loopback", False, 631),
                                  policy.permits("192.168.1.20", "private", False, 631)],
                                 [True, True, False, True])


if __name__ == "__main__":
    unittest.main()
