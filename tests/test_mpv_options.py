"""D-SINK-43..46 (owner, 2026-10-29): every mpv option is classified, and the
helper's reserved set and trailing pin block are what the classification says.

tests/fixtures/mpv-options.json classifies every option base the installed
mpv lists (allowed, reserved, pinned, warned, base) and FFmpeg's TLS protocol
keys. This file pins the helper to it by CALLING the shipping filter and the
shipping argv builder (rule 12) -- tests/Model.test.js pins the JavaScript
mirror to the same file -- and runs scripts/check-mpv-options.py, the gate
that holds the fixture against the installed mpv, over saved listings, so the
gate is seen red for each thing it is there to catch (rule 14).

F-GATE-37 (2026-12-11): and every FFmpeg key a --demuxer-lavf-o map reaches,
in the fixture's ffmpegSections, which the gate reads from FFmpeg's own
listings -- here the installed n9.1's, saved in tests/fixtures/ffmpeg-n9.1/
-- with the sections, words and read-back sets taken from the helper.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
import importlib.machinery
import importlib.util
import shutil
import tempfile
import unittest

from helper_loader import load_helper

helper = load_helper()
ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "mpv-options.json"
GATE = ROOT / "scripts" / "check-mpv-options.py"
SAVED = ROOT / "tests" / "fixtures" / "ffmpeg-n9.1"
SOCK = "/run/user/1000/omarchy-iptv/mpv.sock"


def load():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def base_of(name):
    return re.sub(r"-(add|append|set|pre|clr|del|remove|toggle)$", "", name.split("=", 1)[0])


class ClassificationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = load()
        cls.options = cls.fixture["options"]

    def klass(self, *wanted):
        return {n for n, e in self.options.items() if e["class"] in wanted}

    def test_the_refused_set_is_the_reserved_and_pinned_classes(self):
        """MPV_RESERVED is exactly what the fixture refuses: the `reserved`
        class and the `pinned` one (a pinned option is refused as a token too,
        the honest half), except a key-pinned list, whose other keys stay the
        user's. `--{` and `--}` are refused by SHAPE, so they are not names in
        the set; that is asserted rather than assumed."""
        refused = {n for n, e in self.options.items()
                   if e["class"] == "reserved" or (e["class"] == "pinned" and "pinKey" not in e)}
        by_shape = {n for n in refused if not helper.MPV_ARG_RE.match(n + "=x")}
        self.assertEqual(by_shape, {"--{", "--}"})
        self.assertEqual(set(helper.MPV_RESERVED), refused - by_shape)
        for name in sorted(refused):
            with self.subTest(name=name):
                self.assertEqual(helper.filter_mpv_args([name + "=x"]), ([], [name + "=x"]))

    def test_the_pin_block_is_the_pinned_class_in_the_fixtures_order(self):
        block = self.fixture["pinBlock"]
        self.assertEqual(block[0], "--watch-later-dir={watchLater}")
        # D-SINK-102: then the relay pin, which carries the spawn's port.
        self.assertEqual(block[1], "--http-proxy=http://127.0.0.1:{relayPort}")
        self.assertEqual(list(helper.MPV_PIN_BLOCK), block[2:])
        pinned = {n for n, e in self.options.items() if e["class"] == "pinned" and e["type"] != "alias"}
        self.assertEqual({base_of(t) for t in block}, pinned)
        for name in pinned:
            self.assertIn(self.options[name]["pin"], block, name)
        dirs = helper.player_dirs(SOCK, "/home/u/.local/state/omarchy-iptv")
        self.assertEqual(helper.mpv_pin_block(dirs, 43210),
                         [t.format(watchLater=dirs["watchLater"], relayPort=43210) for t in block])
        # The last element is D-SINK-13's layer 2 and stays last.
        self.assertEqual(block[-1], helper.MPV_TLS_VERIFY)

    def test_the_model_spells_the_same_pin_block(self):
        """Rule 13 across languages: the JavaScript literal is read here and
        the node suite asserts the same fixture with Model.MPV_PIN_BLOCK."""
        text = (ROOT / "model" / "build.mjs").read_text(encoding="utf-8")
        body = re.search(r"var MPV_PIN_BLOCK = \[(.*?)\n\]", text, re.S).group(1)
        tokens = re.findall(r'^\s+"([^"]+)",?', body, re.M)
        self.assertEqual(tokens + ["--tls-verify=yes"], list(helper.MPV_PIN_BLOCK))
        self.assertIn("MPV_TLS_VERIFY", body.strip().splitlines()[-1])

    def test_every_pin_lands_after_every_user_token(self):
        """The layer-2 shape for every pin: whatever the user's tokens say
        (here, the contrary value of each pinned option, injected PAST the
        filter so the position alone decides), the last occurrence of each
        pinned option is the pin block's."""
        contrary = ["--%s=x" % n[2:] for n in self.klass("pinned") if self.options[n]["type"] != "alias"]
        dirs = helper.player_dirs(SOCK, "/home/u/.local/state/omarchy-iptv")
        # D-SINK-47: the tokens reach mpv through the --include file, which mpv
        # parses at its position (measured); this is the sequence it applies.
        launch = helper.mpv_launch_argv(SOCK, contrary, dirs)
        at = launch.index("--include=" + dirs["mpvArgs"])
        argv = launch[:at] + contrary + launch[at + 1:]
        tail = helper.mpv_pin_block(dirs)
        self.assertEqual(argv[-len(tail):], tail)
        last_user = max(argv.index(t) for t in contrary)
        # An option the block pins with SEVERAL tokens (input-commands: -clr
        # then the paste key; demuxer-lavf-o: two keys, 2026-10-29) ends the
        # argv with exactly those tokens, in the block's order.
        for base in {base_of(t) for t in tail}:
            ours = [t for t in tail if base_of(t) == base]
            positions = [i for i, t in enumerate(argv) if base_of(t) == base]
            self.assertEqual([argv[i] for i in positions[-len(ours):]], ours, base)
            self.assertGreater(positions[-len(ours)], last_user, base)

    def test_the_base_section_holds_only_what_the_fixture_lets_the_plugin_set_first(self):
        argv = helper.mpv_launch_argv(SOCK, [])
        base = argv[1:len(argv) - len(helper.mpv_pin_block(helper.player_dirs(SOCK)))]
        names = {base_of(t) for t in base}
        for name in names:
            self.assertIn(self.options[name]["class"], ("base", "reserved", "pinned", "warned"), name)
        wanted = {n for n, e in self.options.items() if e["class"] == "base" and e["type"] != "alias"}
        self.assertEqual(wanted - names, set())
        # And a `base` option is NOT refused: a user's later token wins.
        for name in sorted(wanted):
            self.assertEqual(helper.filter_mpv_args([name + "=x"])[1], [], name)

    def test_the_warned_class_is_the_handoff_and_disk_sets(self):
        # 2026-10-29 (lane-p1b): an option of another class may warn as well
        # (`warn`): --script-opts is key-pinned now (D-SINK-52) and still warns
        # for ytdl (PO-10); --rtsp-transport joins the warned class (D-SINK-53).
        # --demuxer-lavf-o warned for http_proxy (D-SINK-59) until D-SINK-102
        # refused that key, and --http-proxy is pinned since then.
        warned = self.klass("warned") | {n for n, e in self.options.items() if e.get("warn")}
        self.assertEqual(warned, set(helper.MPV_HANDOFF) | set(helper.MPV_HANDOFF_SCRIPT_OPTS)
                         | {"--ytdl"} | set(helper.MPV_DISK_WARN) | set(helper.MPV_LISTEN_WARN))
        self.assertNotIn("--http-proxy", warned)
        values = {"--ytdl": "yes", "--cache-on-disk": "yes", "--rtsp-transport": "udp"}
        for name in sorted(warned):
            value = values.get(name, "ytdl_hook-x=1")
            self.assertNotEqual(helper.mpv_arg_warnings([name + "=" + value]), [], name)
            self.assertEqual(helper.filter_mpv_args([name + "=" + value])[1], [], name)

    def test_every_alias_takes_its_targets_class_and_a_refused_alias_is_refused(self):
        aliases = {n: e for n, e in self.options.items() if e["type"] == "alias"}
        self.assertGreaterEqual(len(aliases), 31)
        for name, entry in aliases.items():
            target = self.options[base_of(entry["alias"])]
            self.assertEqual(entry["class"], target["class"], name)
        # D-SINK-2 in the other direction: mpv's own alias for a reserved name.
        self.assertEqual(self.options["--watch-later-directory"]["alias"], "--watch-later-dir")
        self.assertIn("--watch-later-directory", helper.MPV_RESERVED)

    def test_string_shaped_options_carry_a_reason(self):
        stringy = ("String", "String list", "Key/value list", "Object settings list", "alias", "removed", "Print")
        for name, entry in self.options.items():
            if entry["type"] in stringy or entry.get("file"):
                self.assertTrue(entry.get("why"), name)

    def test_the_standing_rulings_hold(self):
        """PO-5, PO-10, D-PLY-5, D-SINK-13 layer 4, PO-11, M5-01, D-PLY-27:
        the classification may not quietly overturn one. These are the lines
        that should go red if someone 'completes' the list."""
        o = self.options
        self.assertEqual(o["--ytdl"]["class"], "warned")
        # The owner's decision of 2026-10-29 (D-SINK-52: pin and refuse) moved
        # --script-opts from `warned` to KEY-pinned: one OSC key is the pin
        # block's, a token setting an OSC command or carrying ${ is refused,
        # and PO-10's ytdl handoff warning stands, so it is not refused as a
        # name and it still warns.
        self.assertEqual(o["--script-opts"]["class"], "pinned")
        self.assertIn("pinKey", o["--script-opts"])
        self.assertNotIn("--script-opts", helper.MPV_RESERVED)
        self.assertNotEqual(helper.mpv_arg_warnings(["--script-opts=ytdl_hook-ytdl_path=/x"]), [])
        self.assertEqual(o["--profile"]["class"], "allowed")
        self.assertEqual(o["--tls-ca-file"]["class"], "allowed")
        self.assertEqual(o["--screenshot-dir"]["class"], "base")
        self.assertEqual(o["--cache-on-disk"]["class"], "warned")
        self.assertEqual(o["--gpu-sw"]["class"], "base")
        self.assertEqual(o["--demuxer-lavf-o"]["class"], "pinned")
        self.assertEqual(o["--demuxer-lavf-o"]["pinKey"], "tls_verify=1")
        # The owner's decision 3: only the select menu goes -- and, the
        # owner's decision on D-SINK-61 (2026-10-29), the console with it,
        # mpv's alias included, and on D-SINK-67 (2026-10-29, "yes" to
        # turning stats off), the stats overlay. Commands, the context menu,
        # positioning and the OSC stay.
        for name in ("--load-context-menu", "--load-commands", "--load-positioning", "--osc"):
            self.assertEqual(o[name]["class"], "allowed", name)
        for name in ("--load-select", "--load-console", "--load-osd-console", "--prefetch-playlist",
                     "--load-stats-overlay"):
            self.assertEqual(o[name]["class"], "pinned", name)

    def section_keys(self, *wanted):
        """{key: class} over every section of ffmpegSections whose class is
        one of `wanted` (all of them when none is named)."""
        out = {}
        for section in self.fixture["ffmpegSections"]["sections"].values():
            for key, entry in section["options"].items():
                if not wanted or entry["class"] in wanted:
                    out[key] = entry["class"]
        return out

    def test_the_format_keys_are_the_helpers_whitelist_and_the_filters_words(self):
        """D-SINK-55 (2026-10-29): the demuxer's protocol whitelist is pinned
        (the helper's MPV_DEMUXER_WHITELIST_KEY, read back as exactly
        MPV_PROTOCOL_WHITELIST) and a blacklist is forbidden, both refused in
        a token by the filter's words. lane-p1c (2026-10-29): the format list
        the same way (D-SINK-62, MPV_DEMUXER_FORMATS_KEY and
        MPV_FORMAT_WHITELIST), and the `removed` keys are the read-back's
        DEMUXER_FORMAT_FORBIDDEN (D-SINK-64). [F-GATE-37, 2026-12-11: read from
        ffmpegSections, which folded ffmpegFormat in; format_blacklist, which
        no n9.1 section prints, is a word without a key.]"""
        pinned = self.section_keys("pinned")
        self.assertEqual(set(pinned), {helper.MPV_DEMUXER_WHITELIST_KEY, helper.MPV_DEMUXER_FORMATS_KEY}
                         | set(helper.DEMUXER_TLS_ON))
        self.assertEqual(set(self.section_keys("removed")), set(helper.DEMUXER_FORMAT_FORBIDDEN))
        self.assertEqual(self.section_keys("forbidden").get("protocol_blacklist"), "forbidden")
        self.assertEqual(list(self.fixture["ffmpegSections"]["wordsWithoutKey"]), ["format_blacklist"])
        self.assertNotIn("ffmpegFormat", self.fixture)
        for key, wanted in ((helper.MPV_DEMUXER_WHITELIST_KEY, helper.MPV_PROTOCOL_WHITELIST),
                            (helper.MPV_DEMUXER_FORMATS_KEY, helper.MPV_FORMAT_WHITELIST)):
            self.assertIn("--demuxer-lavf-o-append=%s=%s" % (key, wanted), self.fixture["pinBlock"])
        for key in (helper.MPV_DEMUXER_WHITELIST_KEY, helper.MPV_DEMUXER_FORMATS_KEY, "protocol_blacklist",
                    "format_blacklist", "seg_format_options", "listen_timeout", "prefer_libcurl"):
            for token in ("--demuxer-lavf-o=%s=file" % key, "--demuxer-lavf-o-append=%s=http" % key,
                          '--demuxer-lavf-o="%s"=x' % key):
                self.assertEqual(helper.filter_mpv_args([token]), ([], [token]), token)

    def test_f_gate_37_a_token_is_refused_exactly_for_the_keys_the_sections_refuse(self):
        """F-GATE-37 (2026-12-11). Every key of every section the demuxer map
        reaches, as a --demuxer-lavf-o token through the SHIPPING filter (rule
        12): a pinned, forbidden or removed key is refused, an allowed or
        warned one is kept (warned with its warning when it opens ports). n/a
        keys are not judged: no open the player makes reads them."""
        for topic, section in self.fixture["ffmpegSections"]["sections"].items():
            for key, entry in section["options"].items():
                if entry["class"] == "n/a":
                    continue
                token = "--demuxer-lavf-o-append=%s=1" % key
                with self.subTest(topic=topic, key=key):
                    kept, dropped = helper.filter_mpv_args([token])
                    if entry["class"] in ("pinned", "forbidden", "removed"):
                        self.assertEqual((kept, dropped), ([], [token]))
                    else:
                        self.assertEqual((kept, dropped), ([token], []))

    def test_d_sink_124_and_125_are_refused_as_tokens_and_removed_by_the_read_back(self):
        """D-SINK-124 (http's `method`) and D-SINK-125 (mov's `enable_drefs`
        and `use_absolute_path`), F-GATE-37's two findings: each key is the
        fixture's `removed` class, refused in every spelling of a token by
        the words `method`, `drefs` and `absolute_path` (a --stream-lavf-o
        one as ever), and counted by the read-back whatever it holds, in any
        ASCII case (DEMUXER_FORMAT_FORBIDDEN); the user's other keys stay."""
        sections = self.fixture["ffmpegSections"]["sections"]
        self.assertEqual(sections["protocol=http"]["options"]["method"]["class"], "removed")
        self.assertEqual(sections["protocol=https"]["options"]["method"]["class"], "removed")
        self.assertEqual(sections["demuxer=mov"]["options"]["enable_drefs"]["class"], "removed")
        self.assertEqual(sections["demuxer=mov"]["options"]["use_absolute_path"]["class"], "removed")
        for key in ("method", "enable_drefs", "use_absolute_path"):
            self.assertIn(key, helper.DEMUXER_FORMAT_FORBIDDEN)
            for token in ("--demuxer-lavf-o=%s=1" % key, "--demuxer-lavf-o-append=%s=1" % key,
                          "--demuxer-lavf-o-set=%s=GET" % key, '--demuxer-lavf-o="%s"=1' % key,
                          "--demuxer-lavf-o-add=%%%d%%%s=1" % (len(key), key),
                          "--demuxer-lavf-o=live_start_index=-1,%s=1" % key,
                          "--demuxer-lavf-o-append=%s=1" % key.upper(), "--stream-lavf-o=%s=1" % key):
                with self.subTest(token=token):
                    self.assertEqual(helper.filter_mpv_args([token]), ([], [token]))
            lists = {"protocol_whitelist": helper.MPV_PROTOCOL_WHITELIST, "format_whitelist": helper.MPV_FORMAT_WHITELIST}
            for spelling in (key, key.upper(), key[0].upper() + key[1:]):
                for value in ("1", "0", "", "GET http://h.test/x HTTP/1.1\r\nX:"):
                    self.assertEqual(helper.demuxer_tls_unsafe(dict(lists, **{spelling: value})), 1, (spelling, value))
        kept = "--demuxer-lavf-o=live_start_index=-1,user_agent=x"
        self.assertEqual(helper.filter_mpv_args([kept]), ([kept], []))

    def test_d_sink_121_libcurl_never_joins_a_protocol_list_the_player_is_given(self):
        """D-SINK-121 (2026-12-11). FFmpeg n9.1's own `libcurl` protocol, which
        `prefer_libcurl` chooses for an http(s) open, follows redirects inside
        libcurl, so a hop it follows never passes back through FFmpeg's list or
        the open that checks it. The relay rig measured a set `prefer_libcurl`
        failing closed (R22 on a00f2c58: `Protocol 'libcurl' not on
        whitelist`) only because the pinned list lacks the name. So the name
        is on no list the helper gives the player: the pin block's (as the
        fixture records it and as the shipping argv builder writes it), the
        rtsp addition, and every per-file list channel_load_options composes,
        rtsp's included. The node suite holds the model's list the same way."""
        def names(value):
            return {name.strip() for name in str(value).split(",")}
        self.assertNotIn("libcurl", names(helper.MPV_PROTOCOL_WHITELIST))
        self.assertNotIn("libcurl", names(helper.MPV_RTSP_PROTOCOLS))
        # D-HOST-23 (2026-12-11): and the list of an rtp load, a fourth.
        self.assertNotIn("libcurl", names(helper.MPV_RTP_PROTOCOLS))
        prefix = "--demuxer-lavf-o-append=%s=" % helper.MPV_DEMUXER_WHITELIST_KEY
        argv = helper.mpv_launch_argv(SOCK, [], relay_port=40000)
        lists = [t[len(prefix):] for t in list(self.fixture["pinBlock"]) + argv if t.startswith(prefix)]
        self.assertEqual(len(lists), 2, lists)
        for url in ("http://h.test/a.m3u8", "rtsp://h.test/live", "rtmp://h.test/x", "rtp://239.255.0.2:5006",
                    "udp://239.255.0.1:5004"):
            for transport in ("", "tcp"):
                target = {"url": url, "headers": {}}
                if transport:
                    target["transport"] = transport
                for key, value in helper.channel_load_options(target, "ua", "http://iptv:t@127.0.0.1:9"):
                    if key == "demuxer-lavf-o-append" and value.startswith(helper.MPV_DEMUXER_WHITELIST_KEY + "="):
                        lists.append(value.split("=", 1)[1])
        self.assertEqual(len(lists), 4, lists)
        self.assertEqual(sorted(set(lists[2:])), sorted({helper.MPV_PROTOCOL_WHITELIST + "," + helper.MPV_RTSP_PROTOCOLS,
                                                         helper.MPV_RTP_PROTOCOLS}))
        for value in lists:
            self.assertNotIn("libcurl", names(value), value)

    def test_d_host_23_rtp_flags_is_refused_as_a_token_and_removed_by_the_read_back(self):
        """D-HOST-23 (2026-12-11; the lead's calls J3 and J6 under the owner's
        standing authority of 2026-11-09). The helper's own loadfile of an
        rtp:// channel reaches FFmpeg's rtp demuxer, so the fixture
        classifies that demuxer's section. `rtp_flags` is its `removed` key:
        written as a number it reaches bits that are not the rtp demuxer's
        own, and 4 made the demuxer fault (measured with ffprobe alone under
        gdb). Refused in every spelling of a token by the word `rtp_flags`
        (a --stream-lavf-o one as ever) and counted by the read-back whatever
        it holds, in any ASCII case. The word does not catch `rtsp_flags`,
        which stays allowed exactly as it was (G10), nor any other key the
        fixture allows; `listen_timeout`, removed for rtsp, is removed here
        under the one class a name has."""
        section = self.fixture["ffmpegSections"]["sections"]["demuxer=rtp"]
        self.assertEqual(section["header"], "RTP demuxer")
        classes = {key: entry["class"] for key, entry in section["options"].items()}
        self.assertEqual(classes, {"rtp_flags": "removed", "listen_timeout": "removed", "localaddr": "allowed",
                                   "allowed_media_types": "allowed", "reorder_queue_size": "allowed",
                                   "buffer_size": "allowed", "pkt_size": "allowed"})
        self.assertEqual((section["options"]["rtp_flags"]["constants"], section["options"]["rtp_flags"]["default"]),
                         (["filter_src"], "0"))
        self.assertEqual((section["options"]["listen_timeout"]["type"], section["options"]["listen_timeout"]["default"]),
                         ("duration", "10"))
        self.assertIs(section["options"]["pkt_size"]["listed"], False)
        self.assertIn("rtp_flags", helper.MPV_DEMUXER_TLS_WORDS)
        self.assertIn("rtp_flags", helper.DEMUXER_FORMAT_FORBIDDEN)
        key = "rtp_flags"
        for token in ("--demuxer-lavf-o=%s=4" % key, "--demuxer-lavf-o-append=%s=filter_src" % key,
                      "--demuxer-lavf-o-set=%s=1" % key, '--demuxer-lavf-o="%s"=4' % key,
                      "--demuxer-lavf-o-add=%%%d%%%s=4" % (len(key), key), "--demuxer-lavf-o=live_start_index=-1,%s=4" % key,
                      "--demuxer-lavf-o-append=%s=4" % key.upper(), "--demuxer-lavf-o=Rtp_Flags=0",
                      "--stream-lavf-o=%s=4" % key):
            with self.subTest(token=token):
                self.assertEqual(helper.filter_mpv_args([token]), ([], [token]))
        lists = {"protocol_whitelist": helper.MPV_PROTOCOL_WHITELIST, "format_whitelist": helper.MPV_FORMAT_WHITELIST}
        for spelling in (key, key.upper(), "Rtp_Flags"):
            for value in ("4", "0", "", "filter_src", "1"):
                self.assertEqual(helper.demuxer_tls_unsafe(dict(lists, **{spelling: value})), 1, (spelling, value))
        # G10: rtsp_flags is judged exactly as before the word was added --
        # kept as a token unless it holds the older word `listen`, and never
        # counted by the read-back.
        for token, kept in (("--demuxer-lavf-o=rtsp_flags=prefer_tcp", True), ("--demuxer-lavf-o-append=rtsp_flags=2", True),
                            ("--demuxer-lavf-o=RTSP_FLAGS=filter_src", True), ("--demuxer-lavf-o=rtsp_flags=listen", False),
                            ("--demuxer-lavf-o=rtsp_flags=filter_src,reorder_queue_size=100,buffer_size=65536", True),
                            ("--demuxer-lavf-o=localaddr=10.0.0.1", True)):
            with self.subTest(token=token):
                self.assertEqual(helper.filter_mpv_args([token]), ([token], []) if kept else ([], [token]))
        for value in ("prefer_tcp", "2", "filter_src", "listen"):
            self.assertEqual(helper.demuxer_tls_unsafe(dict(lists, rtsp_flags=value)), 0, value)
        # And over the whole classification: the new word catches no key but
        # rtp_flags, in any section.
        caught = {key for sec in self.fixture["ffmpegSections"]["sections"].values() for key in sec["options"]
                  if "rtp_flags" in helper.ascii_fold(key)}
        self.assertEqual(caught, {"rtp_flags"})

    def test_d_sink_121_prefer_libcurl_is_refused_as_a_token_and_removed_by_the_read_back(self):
        """D-SINK-121: the key is the fixture's `removed` class -- refused in
        every spelling of a --demuxer-lavf-o token by the word `libcurl`, and
        counted and removed by the read-back (DEMUXER_FORMAT_FORBIDDEN) --
        and never in the TLS section, which the mpv option guard holds to
        `ffmpeg -h protocol=tls`, where FFmpeg n9.1 does not list it."""
        sections = self.fixture["ffmpegSections"]["sections"]
        self.assertEqual(sections["URLContext"]["options"]["prefer_libcurl"]["class"], "removed")
        self.assertNotIn("prefer_libcurl", self.fixture["ffmpegTls"]["options"])
        self.assertIn("prefer_libcurl", helper.DEMUXER_FORMAT_FORBIDDEN)
        # F-GATE-37: recursion_limit, recorded unclassified by D-SINK-121's
        # round, is allowed: it bounds nesting and opens nothing.
        self.assertEqual(sections["AVFormatContext"]["options"]["recursion_limit"]["class"], "allowed")
        for token in ("--demuxer-lavf-o=prefer_libcurl=1", "--demuxer-lavf-o-append=prefer_libcurl=1",
                      "--demuxer-lavf-o-set=prefer_libcurl=true", '--demuxer-lavf-o="prefer_libcurl"=1',
                      "--demuxer-lavf-o=live_start_index=-1,prefer_libcurl=1",
                      "--demuxer-lavf-o=%14%prefer_libcurl=1", "--stream-lavf-o=prefer_libcurl=1",
                      "--stream-lavf-o-append=prefer_libcurl=1"):
            self.assertEqual(helper.filter_mpv_args([token]), ([], [token]), token)
        lists = {"protocol_whitelist": helper.MPV_PROTOCOL_WHITELIST, "format_whitelist": helper.MPV_FORMAT_WHITELIST}
        for value in ("1", "0", "true", ""):
            self.assertEqual(helper.demuxer_tls_unsafe(dict(lists, prefer_libcurl=value)), 1, value)
        self.assertEqual(helper.demuxer_tls_unsafe(dict(lists, recursion_limit="20")), 0)

    def test_g8_the_numbers_a_class_rests_on_are_held(self):
        """F-GATE-37 round 2, the lead's call G8: the printed range and
        default of every key whose class rests on one are in its entry,
        where the mpv option guard holds them to the listing -- at least the
        six keys G8 names, in rtsp and tls both for the TLS pair -- and
        rtsp_flags' class names the dependency the guard now holds. And the
        two keys round 2's av_opt_next walk found unprinted (G3) are held by
        name with their classes."""
        sections = self.fixture["ffmpegSections"]["sections"]
        held = {(topic, key): {f: e[f] for f in ("range", "default") if f in e}
                for topic, section in sections.items() for key, e in section["options"].items()
                if "range" in e or "default" in e}
        want = {("protocol=tcp", "listen_timeout"): {"range": "-1 to INT_MAX", "default": "-1"},
                ("demuxer=rtsp", "listen_timeout"): {"range": "INT_MIN to INT_MAX", "default": "-1"},
                ("demuxer=rtsp", "rtsp_flags"): {"default": "0"},
                ("demuxer=rtsp", "tls_verify"): {"default": "true"},
                ("demuxer=rtsp", "verify"): {"default": "true"},
                ("demuxer=rtsp", "rtsp_transport"): {"default": "0"}}
        for where, numbers in want.items():
            self.assertEqual(held.get(where), numbers, where)
        tls = self.fixture["ffmpegTls"]["held"]
        self.assertEqual((tls["tls_verify"], tls["verify"]), ({"default": "true"}, {"default": "true"}))
        flags = sections["demuxer=rtsp"]["options"]["rtsp_flags"]
        self.assertEqual(flags["class"], "allowed")
        self.assertIn("listen", flags["constants"])
        # Round 3 (G10): and it names what the guard cannot hold, two FFmpeg
        # source behaviours, with the relay rig's case that observes them.
        for text in ("rtsp listen_timeout's range and default", "tcp listen_timeout's range", "(G8)",
                     "The residual:", "no listing prints", "R26", "(the lead's call G10)"):
            self.assertIn(text, flags["why"])
        rtsp = sections["demuxer=rtsp"]["options"]
        self.assertEqual((rtsp["pkt_size"]["class"], rtsp["pkt_size"]["listed"]), ("allowed", False))
        self.assertEqual((rtsp["rtpflags"]["class"], rtsp["rtpflags"]["listed"]), ("n/a", False))
        unprinted = [key for section in sections.values() for key, e in section["options"].items()
                     if e.get("listed", True) is False]
        # D-HOST-23 (2026-12-11): the rtp demuxer's pkt_size, a name already
        # among them, is the seventeenth entry.
        self.assertEqual((len(unprinted), len(set(unprinted))), (17, 11))
        rtp = sections["demuxer=rtp"]["options"]
        self.assertEqual((rtp["pkt_size"]["class"], rtp["pkt_size"]["listed"]), ("allowed", False))
        self.assertEqual(held.get(("demuxer=rtp", "rtp_flags")), {"default": "0"})
        self.assertEqual(held.get(("demuxer=rtp", "listen_timeout")), {"default": "10"})

    def test_ffmpeg_tls_keys_are_the_helpers_two_sets_and_the_filters_words(self):
        tls = self.fixture["ffmpegTls"]
        self.assertEqual(set(tls["words"]), set(helper.MPV_DEMUXER_TLS_WORDS))
        self.assertEqual({k for k, c in tls["options"].items() if c == "pinned"}, set(helper.DEMUXER_TLS_ON))
        self.assertEqual({k for k, c in tls["options"].items() if c == "forbidden"}, set(helper.DEMUXER_TLS_FORBIDDEN))
        for key, klass in tls["options"].items():
            token = "--demuxer-lavf-o=%s=1" % key
            refused = helper.filter_mpv_args([token])[1] == [token]
            self.assertEqual(refused, klass != "allowed" or any(w in key for w in tls["words"]), key)

    def test_the_counts_the_fixture_reports_are_its_own(self):
        counts = {}
        for entry in self.options.values():
            counts[entry["class"]] = counts.get(entry["class"], 0) + 1
        self.assertEqual(counts, self.fixture["counts"])
        self.assertEqual(len(self.options), self.fixture["mpv"]["listed"])


class GateTest(unittest.TestCase):
    """scripts/check-mpv-options.py, over saved listings: green on the
    fixture's own shape, red on each thing it exists to catch. FFmpeg's
    listings are the installed n9.1's (tests/fixtures/ffmpeg-n9.1/), copied
    and edited per test."""

    LISTING = (" --load-select                    Flag (default: yes)\n"
               " --watch-later-dir                String (default: ) [file]\n"
               " --watch-later-directory          alias for watch-later-dir\n")

    def gate(self, fixture, listing=None, ffmpeg=None, env=None, saved=True, helper=None):
        """Run the gate. `ffmpeg` edits the saved listings: {file name: new
        text, or None to delete the file, or a function of the old text}."""
        with tempfile.TemporaryDirectory() as tmp:
            fx = os.path.join(tmp, "fixture.json")
            with open(fx, "w", encoding="utf-8") as fh:
                json.dump(fixture, fh)
            argv = [sys.executable, "-I", str(GATE), "--fixture", fx]
            if listing is not None:
                path = os.path.join(tmp, "listing.txt")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(listing)
                argv += ["--listing", path]
            if saved:
                listings = os.path.join(tmp, "ffmpeg")
                shutil.copytree(SAVED, listings)
                for name, edit in (ffmpeg or {}).items():
                    path = os.path.join(listings, name)
                    if edit is None:
                        os.unlink(path)
                        continue
                    if callable(edit):
                        with open(path, encoding="utf-8") as fh:
                            edit = edit(fh.read())
                    with open(path, "w", encoding="utf-8") as fh:
                        fh.write(edit)
                argv += ["--ffmpeg-listing", listings]
            if helper is not None:
                path = os.path.join(tmp, "omarchy-iptv")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(helper)
                argv += ["--helper", path]
            done = subprocess.run(argv, capture_output=True, text=True, timeout=60, env=env)
            return done.returncode, done.stdout

    def small(self):
        full = load()
        keep = ("--load-select", "--watch-later-dir", "--watch-later-directory")
        return dict(full, options={k: full["options"][k] for k in keep})

    def entry(self, fixture, topic, key):
        return fixture["ffmpegSections"]["sections"][topic]["options"][key]

    def test_green_when_everything_listed_is_classified(self):
        code, out = self.gate(self.small(), self.LISTING)
        self.assertEqual(code, 0, out)
        self.assertIn("mpv option guard: 3 options classified", out)

    def test_red_on_an_option_the_fixture_does_not_classify(self):
        code, out = self.gate(self.small(), self.LISTING + " --brand-new-option         String (default: )\n")
        self.assertEqual(code, 1, out)
        self.assertIn("RED  --brand-new-option: not classified", out)

    def test_red_on_a_deleted_entry(self):
        fixture = self.small()
        del fixture["options"]["--load-select"]
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("RED  --load-select: not classified", out)

    def test_red_on_a_type_or_alias_that_moved(self):
        listing = self.LISTING.replace("Flag (default: yes)", "String (default: )").replace(
            "alias for watch-later-dir", "alias for screenshot-dir")
        code, out = self.gate(self.small(), listing)
        self.assertEqual(code, 1, out)
        self.assertIn("--load-select: the fixture says Flag, this mpv says String", out)
        self.assertIn("--watch-later-directory: an alias of --screenshot-dir here", out)

    def test_red_on_an_alias_classified_apart_from_its_target(self):
        fixture = self.small()
        fixture["options"]["--watch-later-directory"]["class"] = "allowed"
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("alias of --watch-later-dir but classified allowed, not pinned", out)

    def test_red_on_a_string_option_with_no_reason(self):
        fixture = self.small()
        del fixture["options"]["--watch-later-dir"]["why"]
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("--watch-later-dir: a String option needs a one-line `why`", out)

    def test_red_on_an_ffmpeg_tls_key_nobody_classified_or_the_filter_cannot_see(self):
        code, out = self.gate(self.small(), self.LISTING, {"protocol-tls.txt": lambda text: text.replace(
            "tls AVOptions:\n", "tls AVOptions:\n  -new_trust     <string>     ED......... x\n")})
        self.assertEqual(code, 1, out)
        self.assertIn("ffmpeg tls new_trust: not classified", out)
        fixture = self.small()
        fixture["ffmpegTls"]["options"]["mtu"] = "forbidden"
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("ffmpeg tls mtu: forbidden, but the token filter's words", out)

    def test_an_option_this_mpv_lacks_is_a_note_not_red(self):
        code, out = self.gate(self.small(), self.LISTING.splitlines(True)[0])
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE the fixture names 2 option(s) this mpv lacks", out)

    def test_no_mpv_is_77_and_says_so(self):
        env = dict(os.environ, PATH="/nonexistent")
        code, out = self.gate(self.small(), None, env=env)
        self.assertEqual(code, 77, out)
        self.assertIn("SKIP mpv option guard", out)

    def test_the_shipped_fixture_passes_its_own_rules(self):
        code, out = self.gate(load(), "".join(
            " %s  %s\n" % (n, ("alias for %s" % e["alias"]) if e["type"] == "alias" else
                           ("removed [deprecated]" if e["type"] == "removed" else
                            ("Choices: a b" if e["type"] == "Choices" else e["type"] + " (default: )")))
            for n, e in load()["options"].items()))
        self.assertEqual(code, 0, out)
        # F-GATE-37: the one ok line says what it counted on the saved n9.1.
        # D-HOST-23 (2026-12-11): the rtp demuxer's section adds six printed
        # keys (four allowed, two removed), one unprinted, five constants of
        # two keys and two defaults.
        self.assertIn("; 16 FFmpeg TLS keys classified; 243 FFmpeg keys a demuxer map reaches classified in 28"
                      " sections (allowed 158, n/a 58, pinned 6, forbidden 10, removed 10, warned 1), 17 unprinted"
                      " held; 75 constants of 17 keys, 6 ranges and 18 defaults held", out)

    # -- F-GATE-37 (2026-12-11): every section a demuxer map reaches.

    NEW_KEY = "  -brand_new_key     <string>     .D......... a key FFmpeg added\n"

    def test_f_gate_37_red_on_a_new_key_in_each_kind_of_section(self):
        """A key nobody classified, added to a generic section of `-h full`,
        to a protocol's and to a demuxer's listing, and to a protocol and a
        demuxer that had no option class (each now printing one): red for
        each, naming the section and the key."""
        def after(header):
            return lambda text: text.replace(header + " AVOptions:\n", header + " AVOptions:\n" + self.NEW_KEY)
        cases = (("full.txt", after("AVFormatContext"), "ffmpeg AVFormatContext brand_new_key: not classified"),
                 ("full.txt", after("AVIOContext"), "ffmpeg AVIOContext brand_new_key: not classified"),
                 ("full.txt", after("URLContext"), "ffmpeg URLContext brand_new_key: not classified"),
                 ("protocol-http.txt", after("http"), "ffmpeg protocol=http brand_new_key: not classified"),
                 ("protocol-udp.txt", after("udp"), "ffmpeg protocol=udp brand_new_key: not classified"),
                 ("demuxer-hls.txt", after("hls demuxer"), "ffmpeg demuxer=hls brand_new_key: not classified"),
                 ("demuxer-rtsp.txt", after("RTSP demuxer"), "ffmpeg demuxer=rtsp brand_new_key: not classified"),
                 ("protocol-data.txt", "data AVOptions:\n" + self.NEW_KEY,
                  "ffmpeg protocol=data brand_new_key: not classified"),
                 ("demuxer-matroska.txt", lambda text: text + "matroska demuxer AVOptions:\n" + self.NEW_KEY,
                  "ffmpeg demuxer=matroska brand_new_key: not classified"))
        for name, edit, want in cases:
            with self.subTest(want=want):
                code, out = self.gate(self.small(), self.LISTING, {name: edit})
                self.assertEqual(code, 1, out)
                self.assertIn("RED  " + want, out)

    def test_f_gate_37_red_on_a_key_the_listing_drops_and_a_section_it_loses(self):
        drop = lambda text: "".join(l for l in text.splitlines(True) if not l.startswith("  -method "))
        code, out = self.gate(self.small(), self.LISTING, {"protocol-http.txt": drop})
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg protocol=http method: the fixture classifies it, the listing no longer prints it", out)
        self.assertNotIn("protocol=https method", out)
        code, out = self.gate(self.small(), self.LISTING, {"demuxer-mov.txt": None})
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg demuxer=mov: the listing prints no mov,mp4,m4a,3gp,3g2,mj2 section", out)
        self.assertIn("RED  ffmpeg demuxer=mov enable_drefs: the fixture classifies it, the listing no longer prints it", out)
        code, out = self.gate(self.small(), self.LISTING, {"demuxer-ogg.txt": "Unknown format 'ogg'.\n"})
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg demuxer=ogg: the listing names no such demuxer", out)
        code, out = self.gate(self.small(), self.LISTING, {"protocol-tls.txt": lambda text: text.replace(
            "  -verifyhost", "  -verify_host")})
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg tls verifyhost: the fixture classifies it, the listing no longer prints it", out)

    def test_f_gate_37_red_on_a_refused_key_no_word_catches_and_an_allowed_key_one_does(self):
        fixture = self.small()
        for topic in ("protocol=http", "protocol=https"):
            self.entry(fixture, topic, "cookies")["class"] = "forbidden"
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg protocol=http cookies: forbidden, but no word of the token filter"
                      " (MPV_DEMUXER_TLS_WORDS) catches it", out)
        fixture = self.small()
        self.entry(fixture, "demuxer=mov", "use_absolute_path")["class"] = "allowed"
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg demuxer=mov use_absolute_path: allowed, but the token filter's word"
                      " 'absolute_path' refuses every token naming it", out)
        self.assertIn("RED  ffmpeg use_absolute_path: the read-back removes it (DEMUXER_FORMAT_FORBIDDEN),"
                      " but no section classifies it removed", out)
        # A word of the filter that refuses no classified key is a word
        # nobody can account for, unless wordsWithoutKey says why.
        fixture = self.small()
        del fixture["ffmpegSections"]["wordsWithoutKey"]["format_blacklist"]
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("RED  token filter word 'format_blacklist' catches no pinned, forbidden or removed key", out)

    def test_f_gate_37_red_on_a_class_the_helper_does_not_carry_out_or_a_name_with_two(self):
        fixture = self.small()
        for topic in ("protocol=http", "protocol=https"):
            self.entry(fixture, topic, "headers")["class"] = "removed"
        fixture["ffmpegSections"]["wordsWithoutKey"]["headers"] = "x"
        self.entry(fixture, "protocol=tcp", "timeout")["class"] = "maybe"
        self.entry(fixture, "protocol=https", "user_agent")["class"] = "n/a"
        self.entry(fixture, "demuxer=rtsp", "user_agent")["class"] = "warned"
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg protocol=http headers: removed, but the read-back does not remove it", out)
        self.assertIn("RED  ffmpeg protocol=tcp timeout: class 'maybe' is not one of allowed, n/a, pinned,"
                      " forbidden, removed, warned", out)
        self.assertIn("RED  ffmpeg demuxer=rtsp user_agent: warned, but the helper warns only for rtsp_transport", out)
        self.assertIn("RED  ffmpeg user_agent: classified allowed and warned in different sections", out)
        self.assertIn("RED  wordsWithoutKey 'headers' is not a word of the token filter", out)
        self.assertNotIn("https user_agent", out)
        # A pinned key the read-back does not hold to its pin, and a key the
        # read-back removes as a TLS key that nothing classifies forbidden
        # (external_sock is tls's alone).
        fixture = self.small()
        self.entry(fixture, "demuxer=hls", "seg_max_retry")["class"] = "pinned"
        fixture["ffmpegTls"]["options"]["external_sock"] = "pinned"
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg demuxer=hls seg_max_retry: pinned, but it is not in the read-back's"
                      " DEMUXER_PINNED_KEYS", out)
        self.assertIn("RED  ffmpeg external_sock: the read-back removes it (DEMUXER_TLS_FORBIDDEN), but nothing"
                      " classifies it forbidden", out)

    def test_f_gate_37_red_on_a_section_the_helpers_lists_reach_and_the_fixture_lacks(self):
        fixture = self.small()
        del fixture["ffmpegSections"]["sections"]["demuxer=webvtt"]
        fixture["ffmpegSections"]["sections"]["demuxer=sdp"] = {"header": None, "why": "x", "evidence": "y", "options": {}}
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg demuxer=webvtt: not classified -- the helper's lists reach it", out)
        self.assertIn("RED  ffmpeg demuxer=sdp: classified, but no list of the helper's reaches it", out)
        fixture = self.small()
        fixture["ffmpegTls"]["words"] = fixture["ffmpegTls"]["words"][:-1]
        code, out = self.gate(fixture, self.LISTING)
        self.assertEqual(code, 1, out)
        self.assertIn("are not the helper's MPV_DEMUXER_TLS_WORDS", out)

    def test_f_gate_37_red_on_a_type_a_header_or_an_unprinted_key_that_moved(self):
        code, out = self.gate(self.small(), self.LISTING, {
            "protocol-http.txt": lambda text: text.replace("  -method            <string>", "  -method            <int>"),
            "demuxer-asf.txt": lambda text: text.replace("asf demuxer AVOptions:", "asf2 demuxer AVOptions:"),
            "demuxer-mpegts.txt": lambda text: text.replace("mpegts demuxer AVOptions:\n", "mpegts demuxer AVOptions:\n"
                                                            "  -ts_packetsize     <int>        .D......... now printed\n")})
        self.assertEqual(code, 1, out)
        self.assertIn("RED  ffmpeg protocol=http method: the fixture says string, this ffmpeg says int", out)
        self.assertIn("RED  ffmpeg demuxer=asf: the listing prints asf2 demuxer, the fixture says asf demuxer", out)
        self.assertIn("RED  ffmpeg demuxer=mpegts ts_packetsize: now printed (int)", out)

    def test_f_gate_37_no_ffmpeg_is_a_note_not_red(self):
        env = dict(os.environ, PATH="/nonexistent")
        code, out = self.gate(self.small(), self.LISTING, env=env, saved=False)
        self.assertEqual(code, 0, out)
        self.assertIn("; ffmpeg not installed, FFmpeg's TLS keys and the demuxer map's sections not checked", out)

    def test_f_gate_37_red_when_the_helper_does_not_load(self):
        # The lists and sets are read from the helper by call; one that does
        # not load judges no section, and that is red, not a quiet pass.
        for text in ("raise SystemExit('helper_damaged')\n", "def (:\n"):
            with self.subTest(text=text):
                code, out = self.gate(self.small(), self.LISTING, helper=text)
                self.assertEqual(code, 1, out)
                self.assertIn("did not load", out)
                self.assertIn("so FFmpeg's sections were not judged", out)

    # -- F-GATE-37, round 2 (2026-12-11): the red paths round 1's tests
    # recheck found no test for, each seen red here (rule 14).

    def red(self, want, fixture=None, ffmpeg=None, helper=None):
        code, out = self.gate(fixture or self.small(), self.LISTING, ffmpeg, helper=helper)
        self.assertEqual(code, 1, out)
        self.assertIn("RED  " + want, out)
        return out

    def test_f_gate_37_red_on_an_entry_with_no_evidence_or_no_why(self):
        for field in ("evidence", "why"):
            with self.subTest(field=field):
                fixture = self.small()
                del self.entry(fixture, "protocol=http", "user_agent")[field]
                self.red("ffmpeg protocol=http user_agent: needs a one-line `why` and an `evidence` tag", fixture)

    def test_f_gate_37_red_on_a_classless_section_with_no_why_or_with_keys(self):
        fixture = self.small()
        del fixture["ffmpegSections"]["sections"]["protocol=data"]["why"]
        self.red("ffmpeg protocol=data: no option class recorded with no `why`", fixture)
        fixture = self.small()
        fixture["ffmpegSections"]["sections"]["protocol=data"]["options"]["hidden_key"] = {
            "class": "n/a", "listed": False, "why": "x", "evidence": "READ y"}
        self.red("ffmpeg protocol=data: no option class, yet the fixture names keys for it", fixture)

    def test_f_gate_37_red_on_an_empty_listing_for_a_classless_protocol(self):
        # What a failed `-h protocol=data` leaves: neither options nor
        # "Unknown protocol", so nothing says the protocol has no class.
        self.red("ffmpeg protocol=data: the listing neither prints its options nor says it has none",
                 ffmpeg={"protocol-data.txt": ""})

    def test_f_gate_37_red_on_an_allowed_key_a_generic_or_protocol_listing_drops(self):
        def drop(prefix):
            return lambda text: "".join(l for l in text.splitlines(True) if not l.startswith(prefix))
        self.red("ffmpeg AVFormatContext fpsprobesize: the fixture classifies it, the listing no longer prints it",
                 ffmpeg={"full.txt": drop("  -fpsprobesize ")})
        self.red("ffmpeg protocol=http user_agent: the fixture classifies it, the listing no longer prints it",
                 ffmpeg={"protocol-http.txt": drop("  -user_agent ")})

    def test_f_gate_37_the_gate_follows_the_helpers_lists_by_call(self):
        """A stand-in helper whose format list holds one more format than the
        fixture classifies: the gate itself reads the list from the helper it
        is handed and is red on the section, so no copy of the list decides."""
        lines = ["%s = %r" % (name, getattr(helper, name)) for name in (
            "MPV_PROTOCOL_WHITELIST", "MPV_RTSP_PROTOCOLS", "MPV_RTP_PROTOCOLS", "MPV_RTP_FORMATS",
            "MPV_DEMUXER_TLS_WORDS", "DEMUXER_FORMAT_FORBIDDEN",
            "DEMUXER_TLS_FORBIDDEN", "DEMUXER_PINNED_KEYS", "MPV_RTSP_TRANSPORT_KEY")]
        lines.append("MPV_FORMAT_WHITELIST = %r" % (helper.MPV_FORMAT_WHITELIST + ",sdp"))
        lines.append("def ascii_fold(text):\n    return str(text).translate({c: c + 32 for c in range(65, 91)})")
        stand_in = "\n".join(lines) + "\n"
        self.red("ffmpeg demuxer=sdp: not classified -- the helper's lists reach it", helper=stand_in)
        # The same stand-in with the shipped list is green: the stand-in is
        # whole, and the one extra format is what turned it red.
        whole = stand_in.replace(",sdp", "")
        code, out = self.gate(self.small(), self.LISTING, helper=whole)
        self.assertEqual(code, 0, out)
        # D-HOST-23 (J6): the two lists of an rtp load are read the same
        # way. A format or a protocol added to either is a section nobody
        # classified, and the rtp demuxer's section is reached only through
        # MPV_RTP_FORMATS: without `rtp` there it is a section no list reaches.
        rtp_formats = "MPV_RTP_FORMATS = %r" % helper.MPV_RTP_FORMATS
        rtp_protocols = "MPV_RTP_PROTOCOLS = %r" % helper.MPV_RTP_PROTOCOLS
        self.assertIn(rtp_formats, whole)
        self.assertIn(rtp_protocols, whole)
        self.red("ffmpeg demuxer=sap: not classified -- the helper's lists reach it",
                 helper=whole.replace(rtp_formats, "MPV_RTP_FORMATS = %r" % (helper.MPV_RTP_FORMATS + ",sap")))
        self.red("ffmpeg protocol=srtp: not classified -- the helper's lists reach it",
                 helper=whole.replace(rtp_protocols, "MPV_RTP_PROTOCOLS = %r" % (helper.MPV_RTP_PROTOCOLS + ",srtp")))
        self.red("ffmpeg demuxer=rtp: classified, but no list of the helper's reaches it",
                 helper=whole.replace(rtp_formats, "MPV_RTP_FORMATS = 'mpegts'"))

    def test_d_host_23_red_on_the_rtp_demuxers_section(self):
        """D-HOST-23 (J6), each red path seen red on the rtp demuxer's own
        section (rule 14): a key FFmpeg adds there that nobody classified; a
        refused class no word of the token filter catches; the helper's word
        gone, so `rtp_flags` is a removed key a token would keep; the
        read-back no longer removing it; a named constant added under
        `rtp_flags` (a new named bit is a new behaviour); its held default
        or `listen_timeout`'s changed; and the unprinted `pkt_size` printed."""
        add = lambda text: text.replace("  -localaddr ", "  -rtcp_to_source    <boolean>    .D......... x (default false)\n"
                                        "  -localaddr ")
        self.red("ffmpeg demuxer=rtp rtcp_to_source: not classified (boolean) -- a --demuxer-lavf-o key reaches it",
                 ffmpeg={"demuxer-rtp.txt": add})
        fixture = self.small()
        self.entry(fixture, "demuxer=rtp", "reorder_queue_size")["class"] = "removed"
        out = self.red("ffmpeg demuxer=rtp reorder_queue_size: removed, but no word of the token filter"
                       " (MPV_DEMUXER_TLS_WORDS) catches it by its ASCII fold, so a token naming it is kept", fixture)
        self.assertIn("RED  ffmpeg demuxer=rtp reorder_queue_size: removed, but the read-back does not remove it", out)
        names = ("MPV_PROTOCOL_WHITELIST", "MPV_RTSP_PROTOCOLS", "MPV_RTP_PROTOCOLS", "MPV_RTP_FORMATS", "MPV_FORMAT_WHITELIST",
                 "MPV_DEMUXER_TLS_WORDS", "DEMUXER_FORMAT_FORBIDDEN", "DEMUXER_TLS_FORBIDDEN", "DEMUXER_PINNED_KEYS",
                 "MPV_RTSP_TRANSPORT_KEY")
        fold = "def ascii_fold(text):\n    return str(text).translate({c: c + 32 for c in range(65, 91)})\n"

        def stand_in(**change):
            return "\n".join("%s = %r" % (name, change.get(name, getattr(helper, name))) for name in names) + "\n" + fold
        code, out = self.gate(self.small(), self.LISTING, helper=stand_in())
        self.assertEqual(code, 0, out)
        wordless = tuple(w for w in helper.MPV_DEMUXER_TLS_WORDS if w != "rtp_flags")
        fixture = self.small()
        fixture["ffmpegTls"]["words"] = list(wordless)
        self.red("ffmpeg demuxer=rtp rtp_flags: removed, but no word of the token filter (MPV_DEMUXER_TLS_WORDS)"
                 " catches it by its ASCII fold, so a token naming it is kept", fixture,
                 helper=stand_in(MPV_DEMUXER_TLS_WORDS=wordless))
        self.red("ffmpeg demuxer=rtp rtp_flags: removed, but the read-back does not remove it (DEMUXER_FORMAT_FORBIDDEN)",
                 helper=stand_in(DEMUXER_FORMAT_FORBIDDEN=helper.DEMUXER_FORMAT_FORBIDDEN - {"rtp_flags"}))
        bit = lambda text: text.replace("     filter_src ", "     custom_io                    .D......... x\n     filter_src ")
        self.red("ffmpeg demuxer=rtp rtp_flags: prints the constant custom_io, which the fixture does not hold",
                 ffmpeg={"demuxer-rtp.txt": bit})
        self.red("ffmpeg demuxer=rtp rtp_flags: prints the default '4', the fixture holds '0'",
                 ffmpeg={"demuxer-rtp.txt": lambda text: text.replace("set RTP flags (default 0)", "set RTP flags (default 4)")})
        self.red("ffmpeg demuxer=rtp listen_timeout: prints the default '0', the fixture holds '10'",
                 ffmpeg={"demuxer-rtp.txt": lambda text: text.replace("incoming connections (default 10)",
                                                                     "incoming connections (default 0)")})
        self.red("ffmpeg demuxer=rtp listen_timeout: the fixture says duration, this ffmpeg says int",
                 ffmpeg={"demuxer-rtp.txt": lambda text: text.replace("-listen_timeout    <duration>", "-listen_timeout    <int>")})
        shown = lambda text: text.replace("  -localaddr ", "  -pkt_size          <int>        .D......... x\n  -localaddr ")
        self.red("ffmpeg demuxer=rtp pkt_size: now printed (int)", ffmpeg={"demuxer-rtp.txt": shown})
        self.red("ffmpeg demuxer=rtp: the listing prints no RTP demuxer section", ffmpeg={"demuxer-rtp.txt": None})

    # -- G8: the constants, ranges and defaults a class rests on.

    def test_f_gate_37_red_on_a_constant_added_or_dropped(self):
        add = lambda text: text.replace("     satip_raw ", "     bind_any                     .D......... x\n"
                                        "     satip_raw ")
        self.red("ffmpeg demuxer=rtsp rtsp_flags: prints the constant bind_any, which the fixture does not hold",
                 ffmpeg={"demuxer-rtsp.txt": add})
        drop = lambda text: "".join(l for l in text.splitlines(True) if not l.startswith("     listen "))
        self.red("ffmpeg demuxer=rtsp rtsp_flags: the fixture holds the constant listen, the listing no longer"
                 " prints it", ffmpeg={"demuxer-rtsp.txt": drop})
        # A key with no constants that starts printing one is red the same
        # way, in a generic section and in tls's.
        under = lambda key: lambda text: text.replace(key, key + "\n     sneaky                       ED......... x", 1)
        self.red("ffmpeg AVFormatContext recursion_limit: prints the constant sneaky",
                 ffmpeg={"full.txt": under("(from 0 to INT_MAX) (default 10)")})
        self.red("ffmpeg tls tls_verify: prints the constant sneaky",
                 ffmpeg={"protocol-tls.txt": under("Verify the peer certificate (default true)")})

    def test_f_gate_37_red_on_a_held_range_widened_or_no_longer_printed(self):
        widen = lambda text: text.replace("(in milliseconds) (from -1 to INT_MAX)", "(in milliseconds) (from INT_MIN to INT_MAX)")
        self.red("ffmpeg protocol=tcp listen_timeout: prints the range 'INT_MIN to INT_MAX', the fixture holds"
                 " '-1 to INT_MAX'", ffmpeg={"protocol-tcp.txt": widen})
        gone = lambda text: text.replace("(in milliseconds) (from -1 to INT_MAX) ", "(in milliseconds) ")
        self.red("ffmpeg protocol=tcp listen_timeout: the fixture holds its range '-1 to INT_MAX', the listing no"
                 " longer prints one", ffmpeg={"protocol-tcp.txt": gone})

    def test_f_gate_37_red_on_a_held_default_flipped_in_tls_and_in_rtsp(self):
        flip = lambda text: text.replace("  -tls_verify        <boolean>    ED......... Verify the peer certificate"
                                         " (default true)", "  -tls_verify        <boolean>    ED......... Verify"
                                         " the peer certificate (default false)")
        self.red("ffmpeg tls tls_verify: prints the default 'false', the fixture holds 'true'",
                 ffmpeg={"protocol-tls.txt": flip})
        self.red("ffmpeg demuxer=rtsp tls_verify: prints the default 'false', the fixture holds 'true'",
                 ffmpeg={"demuxer-rtsp.txt": flip})
        gone = lambda text: text.replace("Enable external track support. (default false)", "Enable external track support.")
        self.red("ffmpeg demuxer=mov enable_drefs: the fixture holds its default 'false', the listing no longer"
                 " prints one", ffmpeg={"demuxer-mov.txt": gone})

    def test_f_gate_37_red_on_a_hold_that_can_never_be_checked(self):
        fixture = self.small()
        self.entry(fixture, "demuxer=rtsp", "pkt_size")["default"] = "-1"
        self.red("ffmpeg demuxer=rtsp pkt_size: not printed, so the constants, range or default it holds can never"
                 " be checked", fixture)
        fixture = self.small()
        fixture["ffmpegTls"]["held"]["no_such_key"] = {"default": "0"}
        fixture["ffmpegTls"]["held"]["mtu"] = {}
        out = self.red("ffmpeg tls no_such_key: held, but ffmpegTls does not classify it", fixture)
        self.assertIn("RED  ffmpeg tls mtu: held, but it names no constants, range or default", out)

    # -- Round 3 (2026-12-11): two of G8's red paths that round 2's recheck
    # found live and untested (its mutants M29, and M14 with M30).

    def test_f_gate_37_red_when_every_constant_of_a_key_is_gone_or_reshaped(self):
        """A key whose printed constants ALL disappear is red for each one
        the fixture holds, whether the listing lost them or prints them in
        a shape neither reader takes for a constant. A guard that judged a
        dropped constant only while its key still printed another passed
        both, and with them a broken reader, quietly."""
        constants = ("filter_src", "listen", "prefer_tcp", "satip_raw")
        line = "RED  ffmpeg demuxer=rtsp %s: the fixture holds the constant %s, the listing no longer prints it"

        def gone(text):
            return "".join(l for l in text.splitlines(True)
                           if not any(l.startswith("     %s " % name) for name in constants))

        def reshaped(text):
            # As if FFmpeg printed a constant as "  =name": no key line, and
            # not indented past one.
            return re.sub(r"(?m)^ {5}(\S+) .*$", r"  =\1", text)
        self.assertEqual(self.entry(load(), "demuxer=rtsp", "rtsp_flags")["constants"], list(constants))
        with self.subTest(edit="every constant of rtsp_flags removed"):
            out = self.red(line[5:] % ("rtsp_flags", "filter_src"), ffmpeg={"demuxer-rtsp.txt": gone})
            for name in constants:
                self.assertIn(line % ("rtsp_flags", name), out)
            self.assertNotIn("rtsp_transport: the fixture holds the constant", out)
        with self.subTest(edit="every constant line reshaped"):
            out = self.red(line[5:] % ("rtsp_flags", "filter_src"), ffmpeg={"demuxer-rtsp.txt": reshaped})
            for key, names in (("rtsp_flags", constants),
                               ("rtsp_transport", ("udp", "tcp", "udp_multicast", "http", "https")),
                               ("allowed_media_types", ("video", "audio", "data", "subtitle"))):
                for name in names:
                    self.assertIn(line % (key, name), out)

    def test_f_gate_37_red_on_a_constant_under_a_tls_key_nothing_holds(self):
        """tls's constants are judged for every key ffmpegTls classifies,
        not only the names its `held` map carries: `mtu` holds nothing, and
        a constant printed under it is red. A guard that judged held keys
        alone stayed green here."""
        self.assertNotIn("mtu", load()["ffmpegTls"]["held"])
        self.assertIn("mtu", load()["ffmpegTls"]["options"])
        under = lambda text: text.replace(
            "Maximum Transmission Unit (from 0 to INT_MAX) (default 0)",
            "Maximum Transmission Unit (from 0 to INT_MAX) (default 0)\n     jumbo                        ED......... x", 1)
        self.red("ffmpeg tls mtu: prints the constant jumbo, which the fixture does not hold",
                 ffmpeg={"protocol-tls.txt": under})


class SectionReaderTest(unittest.TestCase):
    """F-GATE-37: the gate's readers, called (rule 12) on the saved n9.1
    listings and on the helper this tree ships."""

    @classmethod
    def setUpClass(cls):
        loader = importlib.machinery.SourceFileLoader("check_mpv_options", str(GATE))
        cls.gate = importlib.util.module_from_spec(importlib.util.spec_from_loader("check_mpv_options", loader))
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            loader.exec_module(cls.gate)
        finally:
            sys.dont_write_bytecode = previous

    def read(self, name):
        return (SAVED / name).read_text(encoding="utf-8")

    def test_the_sections_are_the_helpers_lists(self):
        topics = self.gate.helper_topics(helper)
        self.assertEqual(topics[:3], ["AVFormatContext", "AVIOContext", "URLContext"])
        protocols = [t.split("=", 1)[1] for t in topics if t.startswith("protocol=")]
        demuxers = [t.split("=", 1)[1] for t in topics if t.startswith("demuxer=")]
        self.assertEqual(protocols, [p for p in (helper.MPV_PROTOCOL_WHITELIST + "," + helper.MPV_RTSP_PROTOCOLS).split(",")
                                     if p != "tls"])
        # D-HOST-23: the rtp load's protocols are rtsp's addition already;
        # its formats add the rtp demuxer, last.
        self.assertEqual(set(helper.MPV_RTP_PROTOCOLS.split(",")) - set(protocols), set())
        self.assertEqual(demuxers, helper.MPV_FORMAT_WHITELIST.split(",") + ["rtp"])
        self.assertEqual(sorted(topics), sorted(load()["ffmpegSections"]["sections"]))

    def test_full_reads_its_three_sections_and_nothing_else(self):
        parsed = dict(self.gate.parse_sections(self.read("full.txt")))
        self.assertEqual({k: len(v) for k, v in parsed.items()},
                         {"AVFormatContext": 40, "AVIOContext": 1, "URLContext": 4})
        self.assertEqual(parsed["URLContext"]["prefer_libcurl"], "boolean")
        self.assertNotIn("direct", parsed["AVFormatContext"])  # avioflags' constant, a value

    def test_a_protocol_listing_reads_keys_not_constants(self):
        [(header, keys)] = self.gate.parse_sections(self.read("protocol-http.txt"))
        self.assertEqual(header, "http")
        self.assertEqual(len(keys), 33)
        self.assertEqual((keys["method"], keys["auth_type"], keys["post_data"]), ("string", "int", "binary"))
        self.assertNotIn("basic", keys)
        self.assertEqual(self.gate.parse_sections(self.read("protocol-data.txt")), [])
        # A constant is indented past a key's two spaces; one that began with
        # a dash would still be a value, not a key.
        [(header, keys)] = self.gate.parse_sections("x AVOptions:\n  -mode   <int>   .D.. m\n"
                                                     "     -1    -1   .D.. a value\n")
        self.assertEqual(keys, {"mode": "int"})

    def test_a_demuxer_listing_reads_its_one_block(self):
        [(header, keys)] = self.gate.parse_sections(self.read("demuxer-mov.txt"))
        self.assertEqual(header, "mov,mp4,m4a,3gp,3g2,mj2")
        self.assertEqual(len(keys), 18)
        self.assertEqual(keys["enable_drefs"], "boolean")
        self.assertEqual(self.gate.parse_sections(self.read("demuxer-matroska.txt")), [])
        [(header, keys)] = self.gate.parse_sections(self.read("demuxer-live_flv.txt"))
        self.assertEqual((header, sorted(keys)), ("(live) flv/kux demuxer",
                                                  ["flv_full_metadata", "flv_ignore_prevtag", "flv_metadata"]))

    def test_an_option_line_of_an_unknown_shape_is_a_key_not_a_skip(self):
        parsed = self.gate.parse_sections("x AVOptions:\n  -odd_one\n  -typed <int> .D.\n     const 1\nEnd\n  -after <int>\n")
        self.assertEqual(parsed, [("x", {"odd_one": "?", "typed": "int"})])

    def test_g8_the_details_reader_reads_constants_ranges_and_defaults(self):
        """F-GATE-37 round 2 (G8): each key's named constants, in the order
        printed, its "(from X to Y)" and its "(default Z)", the help text's
        own parentheses left alone."""
        [(_, rtsp)] = self.gate.parse_section_details(self.read("demuxer-rtsp.txt"))
        self.assertEqual(rtsp["rtsp_flags"], {"type": "flags", "constants": ["filter_src", "listen", "prefer_tcp",
                                                                               "satip_raw"],
                                              "range": None, "default": "0"})
        self.assertEqual(rtsp["rtsp_transport"]["constants"], ["udp", "tcp", "udp_multicast", "http", "https"])
        # "(-1 is infinite, imply flag listen)" is help, not a range.
        self.assertEqual((rtsp["listen_timeout"]["range"], rtsp["listen_timeout"]["default"]), ("INT_MIN to INT_MAX", "-1"))
        self.assertEqual(rtsp["user_agent"]["default"], '"Lavf63.16.100"')
        self.assertEqual(rtsp["ca_file"], {"type": "string", "constants": [], "range": None, "default": None})
        [(_, tcp)] = self.gate.parse_section_details(self.read("protocol-tcp.txt"))
        self.assertEqual((tcp["listen_timeout"]["range"], tcp["listen_timeout"]["default"]), ("-1 to INT_MAX", "-1"))
        full = dict(self.gate.parse_section_details(self.read("full.txt")))
        self.assertEqual(full["AVFormatContext"]["strict"]["constants"], ["very", "strict", "normal", "unofficial",
                                                                         "experimental"])
        self.assertEqual(full["AVFormatContext"]["strict"]["default"], "normal")
        self.assertEqual(full["AVFormatContext"]["dump_separator"]["default"], '", "')
        self.assertEqual(len(full["AVFormatContext"]["fflags"]["constants"]), 13)
        # A constant line before any key, and a line ending in a parenthesis
        # that is not a default, read as nothing.
        parsed = self.gate.parse_section_details("x AVOptions:\n     orphan  .D.\n  -k <int> .D. a (b)\n")
        self.assertEqual(parsed, [("x", {"k": {"type": "int", "constants": [], "range": None, "default": None}})])


if __name__ == "__main__":
    unittest.main()
