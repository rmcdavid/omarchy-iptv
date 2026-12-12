#!/usr/bin/env python3
"""scripts/check-mpv-options.py -- every mpv option is a decision (D-SINK-43..46).

The owner's decision of 2026-10-29: the player keeps a user's mpvArgs and
their mpv.conf, PINS on the launch argv every option a security layer depends
on, RESERVES the names that undo a layer, and CLASSIFIES every option the
installed mpv offers, so that an option nobody has thought about is a red
gate rather than a default. tests/fixtures/mpv-options.json is that
classification; both mirrors' MPV_RESERVED and the trailing pin block are
pinned to it by the unit tests. This script holds it against the mpv that is
actually installed:

  RED   an option base `mpv --list-options` prints that the fixture does not
        classify -- a new mpv option, which is a decision for a person
  RED   an option whose type or alias target is not what the fixture says,
        because the classification was made for the old shape
  RED   a fixture entry that breaks the fixture's own rules: a class that is
        not one of the five, a string-shaped or [file] option with no `why`,
        an alias whose class is not its target's
  NOTE  an option the fixture names that this mpv lacks (an older build, a
        different configure) -- reported, never red

and, when the ffmpeg CLI is installed, FFmpeg's own TLS protocol options
(`ffmpeg -h protocol=tls`), because a key in `--demuxer-lavf-o` configures
the TLS protocol of every HLS segment open (D-SINK-43) and the helper's
read-back judges those keys by name: an option FFmpeg adds there is RED until
it is classified, and every key the fixture forbids or pins must contain one
of the words the token filter refuses (MPV_DEMUXER_TLS_WORDS), so the two
layers cover the same keys.

F-GATE-37 (2026-12-11; the lead's call E1 under the owner's standing
authority of 2026-11-09): and EVERY other section such a key can configure
on a stream the player opens -- `ffmpeg -h full`'s AVFormatContext,
AVIOContext and URLContext, `-h protocol=X` for every protocol on the
helper's MPV_PROTOCOL_WHITELIST and MPV_RTSP_PROTOCOLS but tls, and
`-h demuxer=X` for every format on its MPV_FORMAT_WHITELIST -- against the
fixture's ffmpegSections. The lists, the words, the fold and the read-back's
sets are the helper's own, loaded from bin/omarchy-iptv by call (rule 13),
never a copy. D-HOST-23 (2026-12-11; the lead's call J6 under the same
authority): and every protocol and format on the two lists the helper's own
loadfile of an rtp:// channel carries, MPV_RTP_PROTOCOLS and MPV_RTP_FORMATS,
read the same way, which is how `demuxer=rtp` joins the sections:

  RED   a key a section prints that the fixture does not classify, a
        section a list reaches that the fixture lacks (or the reverse), a
        fixture key the listing no longer prints, a printed key's type or a
        section's header that is not what the fixture says
  RED   a class outside the six, a key with no `why` or `evidence`, a name
        with two classes (n/a aside, ffmpegTls included), a pinned,
        forbidden or removed key no word catches by its ASCII fold, an
        allowed key one does, a word that catches no refused key and is not
        in `wordsWithoutKey`, the fixture's words not the helper's, and a
        class the helper's sets do not carry out (removed and the read-back's
        two sets, pinned and DEMUXER_PINNED_KEYS, warned and
        MPV_RTSP_TRANSPORT_KEY)
  RED   (round 2, the lead's call G8) a named constant a printed key lists
        that its entry's `constants` lacks, or one it holds that is no
        longer printed; a held `range` or `default` (the "(from X to Y)" and
        "(default Z)" of a key whose class rests on it) printed otherwise or
        not printed at all; the same for ffmpegTls's `held` against
        `-h protocol=tls`; and a hold on a key nothing prints

A key FFmpeg does not print (`listed: false`) is held unprinted; a NEW key
of that kind is invisible to any `-h` listing (F-GATE-38, open). Four kinds
are: an export or read-only option, one with no flags, and one flagged for
encoding only in a demuxer's class, since `-h demuxer=` asks for the
decoding flag (round 2's av_opt_next walk, by hand, G3).

mpv runs WINDOWLESS and touches nothing of the user's: `--no-config`, no
DISPLAY / WAYLAND_DISPLAY / DBUS_SESSION_BUS_ADDRESS, HOME and every XDG
directory in a temporary directory removed afterwards, RLIMIT_CORE 0, a 30 s
timeout. `--list-options` opens no file and no window.

Exit 0 green, 1 red, 77 when mpv is not installed (scripts/check.sh turns 77
red unless MPV_OPTIONS_SKIP_OK=1, the LOGO_PREFLIGHT_SKIP_OK shape).
`--listing FILE` and `--ffmpeg-listing DIR` read saved output instead of
running the programs (the unit tests use them): DIR holds `full.txt` and
`protocol-X.txt` / `demuxer-X.txt` for each `-h protocol=X` and
`-h demuxer=X`, tls's among them, and a missing file reads as a listing that
printed nothing; tests/fixtures/ffmpeg-n9.1/ is the installed n9.1's. With
no ffmpeg on PATH the FFmpeg half is a note, never red. Stdlib only, ASCII
only.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "mpv-options.json")
CLASSES = ("allowed", "reserved", "pinned", "warned", "base")
STRINGY = ("String", "String list", "Key/value list", "Object settings list", "alias", "removed", "Print")
FFMPEG_CLASSES = ("allowed", "forbidden", "pinned")
LIST_SUFFIX = re.compile(r"-(add|append|set|pre|clr|del|remove|toggle)$")
HELPER = os.path.join(ROOT, "bin", "omarchy-iptv")
# F-GATE-37: the sections `ffmpeg -h full` prints that a demuxer map reaches,
# the classes of ffmpegSections, and the ones a token must be refused for.
GENERIC_SECTIONS = ("AVFormatContext", "AVIOContext", "URLContext")
SECTION_CLASSES = ("allowed", "n/a", "pinned", "forbidden", "removed", "warned")
REFUSED_CLASSES = ("pinned", "forbidden", "removed")
SECTION_HEAD = re.compile(r"^(\S.*) AVOptions:$")
SECTION_KEY = re.compile(r"^  -(\S+)(?:\s+<([^>]*)>)?(.*)$")
# F-GATE-37, round 2 (G8): a named constant of a flags or unit-typed key is
# printed under it, indented past a key's two spaces ("     name  [value]
# flags help"); a key's printed range and default end its line, in that
# order: " (from X to Y)" for each range av_opt_query_ranges gives, then
# " (default Z)" (READ in the listings themselves; MEASURED against
# av_opt_next on the installed libavformat by round 2's walk).
SECTION_CONST = re.compile(r"^ {3,}(\S+)")
SECTION_RANGE = re.compile(r" \(from (.+?) to (.+?)\)")
DEFAULT_MARK = " (default "


def parse_listing(text: str) -> dict[str, dict[str, str]]:
    """`mpv --list-options` -> {"--name": {"type": ..., "alias": ...}}. The
    shape the fixture records: the type word(s) before the first parenthesis
    or bracket, `Choices` for a choice, `alias` with its target."""
    out: dict[str, dict[str, str]] = {}
    for line in text.splitlines():
        m = re.match(r"^ --(\S+)\s+(.*?)\s*$", line)
        if not m:
            continue
        name, desc = "--" + m.group(1), m.group(2)
        a = re.match(r"^alias(?: \[deprecated\])? for (\S+)", desc)
        if a:
            target = a.group(1)
            out[name] = {"type": "alias", "alias": target if target.startswith("--") else "--" + target}
        elif desc.startswith("removed"):
            out[name] = {"type": "removed"}
        elif desc.startswith("Choices:"):
            out[name] = {"type": "Choices"}
        else:
            out[name] = {"type": re.split(r" \(| \[", desc)[0].strip()}
        if "[file]" in desc:
            out[name]["file"] = "1"
    return out


def parse_ffmpeg_tls(text: str) -> list[str]:
    names = []
    inside = False
    for line in text.splitlines():
        if line.startswith("tls AVOptions"):
            inside = True
            continue
        if inside:
            m = re.match(r"^\s+-(\w+)\s", line)
            if m:
                names.append(m.group(1))
            elif line.strip() and not line.startswith(" "):
                inside = False
    return names


def parse_section_details(text: str) -> list[tuple[str, dict[str, dict]]]:
    """An `ffmpeg -h` listing -> [(header, {key: {"type", "constants",
    "range", "default"}})], in order: each `<header> AVOptions:` line opens a
    section, each `  -name <type>` line in it is a key, a line indented
    further is a named constant of the key above it (a value, not a key), and
    any other unindented line ends it. A `  -` line with no type reads as
    type `?`, so a shape this reader does not know is a key, not a skip.
    `range` is "X to Y" (ranges joined by "; "), `default` the text inside
    "(default ...)"; each is None where the line prints none."""
    out: list[tuple[str, dict[str, dict]]] = []
    keys: dict[str, dict] | None = None
    last: dict | None = None
    for line in text.splitlines():
        head = SECTION_HEAD.match(line)
        if head:
            keys, last = {}, None
            out.append((head.group(1), keys))
            continue
        if keys is None:
            continue
        key = SECTION_KEY.match(line)
        if key:
            rest = key.group(3).rstrip()
            default = None
            cut = rest.rfind(DEFAULT_MARK)
            if cut >= 0 and rest.endswith(")"):
                default = rest[cut + len(DEFAULT_MARK):-1]
                rest = rest[:cut]
            ranges = ["%s to %s" % pair for pair in SECTION_RANGE.findall(rest)]
            last = {"type": key.group(2) or "?", "constants": [], "range": "; ".join(ranges) or None,
                    "default": default}
            keys[key.group(1)] = last
            continue
        const = SECTION_CONST.match(line)
        if const and last is not None:
            last["constants"].append(const.group(1))
        elif line.strip() and not line.startswith(" "):
            keys, last = None, None
    return out


def parse_sections(text: str) -> list[tuple[str, dict[str, str]]]:
    """An `ffmpeg -h` listing -> [(header, {key: type})]: the details'
    reader, read for each key's type alone."""
    return [(header, {key: detail["type"] for key, detail in keys.items()})
            for header, keys in parse_section_details(text)]


HELD = ("range", "default")


def detail_problems(where: str, want: dict, got: dict) -> list[str]:
    """G8: one printed key's named constants, and the range and default the
    fixture holds for it, against what the listing prints. A constant added
    or dropped, a held range or default changed, or one the listing no
    longer prints, is red: the key's class was decided on them."""
    out = []
    have = list(want.get("constants") or [])
    printed = list(got.get("constants") or [])
    for name in printed:
        if name not in have:
            out.append("%s: prints the constant %s, which the fixture does not hold -- re-decide the key's class"
                       % (where, name))
    for name in have:
        if name not in printed:
            out.append("%s: the fixture holds the constant %s, the listing no longer prints it" % (where, name))
    for field in HELD:
        if field not in want:
            continue
        if got.get(field) is None:
            out.append("%s: the fixture holds its %s %r, the listing no longer prints one" % (where, field, want[field]))
        elif got[field] != want[field]:
            out.append("%s: prints the %s %r, the fixture holds %r -- re-decide the key's class"
                       % (where, field, got[field], want[field]))
    return out


def load_helper(path: str):
    """bin/omarchy-iptv as a module, its lists and sets read by call (rule
    13). No bytecode is written beside it (F-HARNESS-116's reason)."""
    loader = importlib.machinery.SourceFileLoader("omarchy_iptv_guard", path)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("omarchy_iptv_guard", loader))
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def helper_topics(helper) -> list[str]:
    """The sections a demuxer map reaches, from the helper's own lists: the
    three generic ones, every protocol the player may open below a demuxer
    but tls (ffmpegTls), and every format it may demux. The pinned lists,
    rtsp's per-file addition, and (D-HOST-23) the two lists the helper's
    loadfile of an rtp:// channel carries for that file."""
    topics = list(GENERIC_SECTIONS)
    protocols = (helper.MPV_PROTOCOL_WHITELIST.split(",") + helper.MPV_RTSP_PROTOCOLS.split(",")
                 + helper.MPV_RTP_PROTOCOLS.split(","))
    for name in protocols:
        if name and name != "tls" and "protocol=" + name not in topics:
            topics.append("protocol=" + name)
    for name in helper.MPV_FORMAT_WHITELIST.split(",") + helper.MPV_RTP_FORMATS.split(","):
        if name and "demuxer=" + name not in topics:
            topics.append("demuxer=" + name)
    return topics


def listing_file(topic: str) -> str:
    return "full.txt" if topic in GENERIC_SECTIONS or topic == "full" else topic.replace("=", "-", 1) + ".txt"


def word_for(helper, key: str) -> str:
    folded = helper.ascii_fold(key)
    return next((word for word in helper.MPV_DEMUXER_TLS_WORDS if word in folded), "")


def section_fixture_problems(fixture: dict, helper) -> list[str]:
    """ffmpegSections against itself, ffmpegTls and the helper: no ffmpeg
    needed, so this half is red without one too."""
    out = []
    sections = (fixture.get("ffmpegSections") or {}).get("sections")
    if not isinstance(sections, dict) or not sections:
        return ["ffmpegSections: no sections -- F-GATE-37's classification is missing"]
    tls = fixture.get("ffmpegTls") or {}
    words = list(helper.MPV_DEMUXER_TLS_WORDS)
    if list(tls.get("words") or []) != words:
        out.append("ffmpegTls words %s are not the helper's MPV_DEMUXER_TLS_WORDS %s" % (tls.get("words"), words))
    want = helper_topics(helper)
    for topic in want:
        if topic not in sections:
            out.append("ffmpeg %s: not classified -- the helper's lists reach it, so add its section to ffmpegSections" % topic)
    for topic in sections:
        if topic not in want:
            out.append("ffmpeg %s: classified, but no list of the helper's reaches it -- drop the section or say why" % topic)
    classes: dict[str, set[str]] = {}
    for key, klass in (tls.get("options") or {}).items():
        classes.setdefault(key, set()).add(klass)
    for topic, section in sections.items():
        options = section.get("options") or {}
        if section.get("header") is None:
            if not section.get("why"):
                out.append("ffmpeg %s: no option class recorded with no `why`" % topic)
            if options:
                out.append("ffmpeg %s: no option class, yet the fixture names keys for it" % topic)
        for key, entry in options.items():
            where = "ffmpeg %s %s" % (topic, key)
            klass = entry.get("class")
            if klass not in SECTION_CLASSES:
                out.append("%s: class %r is not one of %s" % (where, klass, ", ".join(SECTION_CLASSES)))
            if not entry.get("why") or not entry.get("evidence"):
                out.append("%s: needs a one-line `why` and an `evidence` tag" % where)
            if entry.get("listed", True) is not False and not entry.get("type"):
                out.append("%s: a printed key needs the `type` the listing prints" % where)
            if entry.get("listed", True) is False and any(field in entry for field in ("constants",) + HELD):
                out.append("%s: not printed, so the constants, range or default it holds can never be checked" % where)
            if klass != "n/a":
                classes.setdefault(key, set()).add(klass)
            word = word_for(helper, key)
            if klass in REFUSED_CLASSES and not word:
                out.append("%s: %s, but no word of the token filter (MPV_DEMUXER_TLS_WORDS) catches it by its"
                           " ASCII fold, so a token naming it is kept" % (where, klass))
            if klass == "allowed" and word:
                out.append("%s: allowed, but the token filter's word %r refuses every token naming it" % (where, word))
            if klass == "removed" and helper.ascii_fold(key) not in (helper.DEMUXER_FORMAT_FORBIDDEN | helper.DEMUXER_TLS_FORBIDDEN):
                out.append("%s: removed, but the read-back does not remove it (DEMUXER_FORMAT_FORBIDDEN)" % where)
            if klass == "pinned" and key not in helper.DEMUXER_PINNED_KEYS:
                out.append("%s: pinned, but it is not in the read-back's DEMUXER_PINNED_KEYS" % where)
            if klass == "warned" and key != helper.MPV_RTSP_TRANSPORT_KEY:
                out.append("%s: warned, but the helper warns only for %s" % (where, helper.MPV_RTSP_TRANSPORT_KEY))
    for key, found in sorted(classes.items()):
        if len(found) > 1:
            out.append("ffmpeg %s: classified %s in different sections -- the map is flat, so a name has one class"
                       % (key, " and ".join(sorted(found))))
    for key in sorted(helper.DEMUXER_FORMAT_FORBIDDEN):
        if "removed" not in classes.get(key, set()):
            out.append("ffmpeg %s: the read-back removes it (DEMUXER_FORMAT_FORBIDDEN), but no section classifies it removed" % key)
    for key in sorted(helper.DEMUXER_TLS_FORBIDDEN):
        if "forbidden" not in classes.get(key, set()):
            out.append("ffmpeg %s: the read-back removes it (DEMUXER_TLS_FORBIDDEN), but nothing classifies it forbidden" % key)
    for key in sorted(helper.DEMUXER_PINNED_KEYS):
        if "pinned" not in classes.get(key, set()):
            out.append("ffmpeg %s: the read-back requires it (DEMUXER_PINNED_KEYS), but nothing classifies it pinned" % key)
    refused = [key for key, found in classes.items() if found & set(REFUSED_CLASSES)]
    spare = (fixture.get("ffmpegSections") or {}).get("wordsWithoutKey") or {}
    for word in words:
        catches = [key for key in refused if word in helper.ascii_fold(key)]
        if not catches and word not in spare:
            out.append("token filter word %r catches no pinned, forbidden or removed key -- name the key, or record it in wordsWithoutKey" % word)
        if catches and word in spare:
            out.append("token filter word %r is in wordsWithoutKey, yet it catches %s" % (word, ", ".join(sorted(catches))))
    for word in spare:
        if word not in words:
            out.append("wordsWithoutKey %r is not a word of the token filter" % word)
    return out


def section_listing_problems(fixture: dict, topic: str, text: str | None) -> tuple[list[str], dict[str, str]]:
    """One section's listing against the fixture -> (red lines, {printed key:
    class}). `text` None is a listing that printed nothing."""
    out: list[str] = []
    section = ((fixture.get("ffmpegSections") or {}).get("sections") or {}).get(topic) or {}
    options = section.get("options") or {}
    parsed = parse_section_details(text or "")
    if topic in GENERIC_SECTIONS:
        parsed = [item for item in parsed if item[0] == topic]
    printed: dict[str, str] = {}
    details: dict[str, dict] = {}
    for _, keys in parsed:
        details.update(keys)
        printed.update({key: detail["type"] for key, detail in keys.items()})
    headers = [header for header, _ in parsed]
    want = section.get("header")
    if want is None:
        if parsed:
            out.append("ffmpeg %s: prints %s, where the fixture records no option class" % (topic, ", ".join(headers)))
        elif topic.startswith("demuxer=") and not re.search(r"(?m)^Demuxer \S", text or ""):
            out.append("ffmpeg %s: the listing names no such demuxer" % topic)
        elif topic.startswith("protocol=") and "Unknown protocol" not in (text or ""):
            out.append("ffmpeg %s: the listing neither prints its options nor says it has none" % topic)
    elif not parsed:
        out.append("ffmpeg %s: the listing prints no %s section" % (topic, want))
    elif headers != [want]:
        out.append("ffmpeg %s: the listing prints %s, the fixture says %s -- re-read the section"
                   % (topic, " and ".join(headers), want))
    for key in sorted(printed):
        entry = options.get(key)
        if entry is None:
            out.append("ffmpeg %s %s: not classified (%s) -- a --demuxer-lavf-o key reaches it" % (topic, key, printed[key]))
        elif entry.get("listed", True) is False:
            out.append("ffmpeg %s %s: now printed (%s) -- classify it as a printed key with its type" % (topic, key, printed[key]))
        elif entry.get("type") != printed[key]:
            out.append("ffmpeg %s %s: the fixture says %s, this ffmpeg says %s -- re-classify it"
                       % (topic, key, entry.get("type"), printed[key]))
        else:
            out += detail_problems("ffmpeg %s %s" % (topic, key), entry, details[key])
    for key in sorted(options):
        if options[key].get("listed", True) is not False and key not in printed:
            out.append("ffmpeg %s %s: the fixture classifies it, the listing no longer prints it" % (topic, key))
    return out, {key: (options.get(key) or {}).get("class", "") for key in printed}


def clean_env(home: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if k not in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS", "HYPRLAND_INSTANCE_SIGNATURE",
                        "MPV_HOME", "XDG_CONFIG_DIRS")}
    for key, sub in (("HOME", "home"), ("XDG_CONFIG_HOME", "config"), ("XDG_CACHE_HOME", "cache"),
                     ("XDG_STATE_HOME", "state"), ("XDG_DATA_HOME", "data"), ("XDG_RUNTIME_DIR", "run")):
        path = os.path.join(home, sub)
        os.makedirs(path, mode=0o700, exist_ok=True)
        env[key] = path
    return env


def no_core() -> None:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_listing(argv: list[str]) -> str:
    return run_listings([argv])[0]


def run_listings(argvs: list[list[str]]) -> list[str]:
    """Each argv's stdout, every one run in one temporary HOME."""
    home = tempfile.mkdtemp(prefix="mpv-options-")
    try:
        env = clean_env(home)
        return [subprocess.run(argv, env=env, cwd=home, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=30, preexec_fn=no_core).stdout for argv in argvs]
    finally:
        shutil.rmtree(home, ignore_errors=True)


def fixture_problems(fixture: dict) -> list[str]:
    out = []
    options = fixture.get("options") or {}
    for name, entry in options.items():
        klass = entry.get("class")
        if klass not in CLASSES:
            out.append("%s: class %r is not one of %s" % (name, klass, ", ".join(CLASSES)))
        if (entry.get("type") in STRINGY or entry.get("file")) and not entry.get("why"):
            out.append("%s: a %s option needs a one-line `why`" % (name, entry.get("type")))
        if entry.get("type") == "alias":
            target = options.get(LIST_SUFFIX.sub("", entry.get("alias", "")))
            if target is None:
                out.append("%s: alias of %s, which the fixture does not name" % (name, entry.get("alias")))
            elif target.get("class") != klass:
                out.append("%s: alias of %s but classified %s, not %s" % (name, entry.get("alias"), klass, target.get("class")))
        if klass == "pinned" and entry.get("type") != "alias" and not entry.get("pin"):
            out.append("%s: pinned with no `pin` token" % name)
    tls = fixture.get("ffmpegTls") or {}
    words = tls.get("words") or []
    for key, klass in (tls.get("options") or {}).items():
        if klass not in FFMPEG_CLASSES:
            out.append("ffmpeg tls %s: class %r is not one of %s" % (key, klass, ", ".join(FFMPEG_CLASSES)))
        elif klass != "allowed" and not any(word in key for word in words):
            out.append("ffmpeg tls %s: %s, but the token filter's words (%s) do not catch it" % (key, klass, ", ".join(words)))
    for key, entry in (tls.get("held") or {}).items():
        if key not in (tls.get("options") or {}):
            out.append("ffmpeg tls %s: held, but ffmpegTls does not classify it" % key)
        elif not isinstance(entry, dict) or not any(field in entry for field in ("constants",) + HELD):
            out.append("ffmpeg tls %s: held, but it names no constants, range or default" % key)
    return out


def main(argv: list[str]) -> int:
    args = {"--listing": None, "--ffmpeg-listing": None, "--mpv": "mpv", "--ffmpeg": "ffmpeg", "--fixture": FIXTURE,
            "--helper": HELPER}
    i = 0
    while i < len(argv):
        if argv[i] not in args or i + 1 >= len(argv):
            print("usage: check-mpv-options.py [--mpv PATH | --listing FILE] [--ffmpeg PATH | --ffmpeg-listing DIR]"
                  " [--fixture FILE] [--helper FILE]")
            return 2
        args[argv[i]] = argv[i + 1]
        i += 2
    with open(args["--fixture"], encoding="utf-8") as fh:
        fixture = json.load(fh)
    red = fixture_problems(fixture)
    try:
        helper = load_helper(args["--helper"])
    except (Exception, SystemExit) as error:  # a damaged helper refuses with SystemExit
        helper = None
        red.append("the helper at %s did not load (%s), so FFmpeg's sections were not judged"
                   % (args["--helper"], type(error).__name__))
    topics = helper_topics(helper) if helper is not None else []
    if helper is not None:
        red += section_fixture_problems(fixture, helper)
    if args["--listing"]:
        with open(args["--listing"], encoding="utf-8") as fh:
            listing = fh.read()
        source = args["--listing"]
    else:
        mpv = shutil.which(args["--mpv"])
        if not mpv:
            print("SKIP mpv option guard: no mpv on PATH, so nothing was classified")
            return 77
        listing = run_listing([mpv, "--no-config", "--list-options"])
        source = mpv
    live = parse_listing(listing)
    if not live:
        red.append("%s printed no option at all" % source)
    options = fixture.get("options") or {}
    for name in sorted(set(live) - set(options)):
        red.append("%s: not classified (%s) -- add it to tests/fixtures/mpv-options.json with a class and a why" % (name, live[name]["type"]))
    for name in sorted(set(live) & set(options)):
        want, got = options[name], live[name]
        if want.get("type") != got["type"]:
            red.append("%s: the fixture says %s, this mpv says %s -- re-classify it" % (name, want.get("type"), got["type"]))
        if got["type"] == "alias" and want.get("alias") != got.get("alias"):
            red.append("%s: an alias of %s here, the fixture says %s" % (name, got.get("alias"), want.get("alias")))
    missing = sorted(set(options) - set(live))
    # FFmpeg: tls's keys, then every section a demuxer map reaches (F-GATE-37).
    wanted = ["protocol=tls", "full"] + [topic for topic in topics if topic not in GENERIC_SECTIONS]
    texts: dict[str, str | None] | None
    if args["--ffmpeg-listing"]:
        texts = {}
        for topic in wanted:
            path = os.path.join(args["--ffmpeg-listing"], listing_file(topic))
            try:
                with open(path, encoding="utf-8") as fh:
                    texts[topic] = fh.read()
            except FileNotFoundError:
                texts[topic] = None
    else:
        ffmpeg = shutil.which(args["--ffmpeg"])
        texts = dict(zip(wanted, run_listings([[ffmpeg, "-hide_banner", "-h", topic] for topic in wanted]))) if ffmpeg else None
    ff_note = ""
    if texts is None:
        ff_note = "; ffmpeg not installed, FFmpeg's TLS keys and the demuxer map's sections not checked"
    else:
        keys = parse_ffmpeg_tls(texts.get("protocol=tls") or "")
        known = (fixture.get("ffmpegTls") or {}).get("options") or {}
        if not keys:
            red.append("ffmpeg -h protocol=tls listed no option")
        for key in keys:
            if key not in known:
                red.append("ffmpeg tls %s: not classified -- a --demuxer-lavf-o key reaches it for every HLS segment" % key)
        for key in sorted(set(known) - set(keys)) if keys else []:
            red.append("ffmpeg tls %s: the fixture classifies it, the listing no longer prints it" % key)
        # G8: tls's constants, and the range and default ffmpegTls `held`
        # names, read the way every other section's are.
        held = (fixture.get("ffmpegTls") or {}).get("held") or {}
        tls_details: dict[str, dict] = {}
        for header, found in parse_section_details(texts.get("protocol=tls") or ""):
            if header == "tls":
                tls_details.update(found)
        for key in keys:
            if key in known and key in tls_details:
                red += detail_problems("ffmpeg tls %s" % key, held.get(key) or {}, tls_details[key])
        ff_note = "; %d FFmpeg TLS keys classified" % len([k for k in keys if k in known])
        if helper is not None:
            section_counts = {klass: 0 for klass in SECTION_CLASSES}
            printed_total = 0
            for topic in topics:
                problems, printed = section_listing_problems(
                    fixture, topic, texts.get("full" if topic in GENERIC_SECTIONS else topic))
                red += problems
                printed_total += len(printed)
                for klass in printed.values():
                    if klass in section_counts:
                        section_counts[klass] += 1
            sections = (fixture.get("ffmpegSections") or {}).get("sections") or {}
            unprinted = sum(1 for section in sections.values() for entry in (section.get("options") or {}).values()
                            if entry.get("listed", True) is False)
            ff_note += ("; %d FFmpeg keys a demuxer map reaches classified in %d sections (%s), %d unprinted held"
                        % (sum(section_counts.values()), len(topics),
                           ", ".join("%s %d" % (k, section_counts[k]) for k in SECTION_CLASSES), unprinted))
            if sum(section_counts.values()) != printed_total:
                ff_note += " of %d printed" % printed_total
            entries = [entry for section in sections.values() for entry in (section.get("options") or {}).values()]
            entries += [entry for entry in held.values() if isinstance(entry, dict)]
            ff_note += ("; %d constants of %d keys, %d ranges and %d defaults held"
                        % (sum(len(entry.get("constants") or []) for entry in entries),
                           sum(1 for entry in entries if entry.get("constants")),
                           sum(1 for entry in entries if "range" in entry),
                           sum(1 for entry in entries if "default" in entry)))
    counts = {klass: 0 for klass in CLASSES}
    for name in live:
        klass = (options.get(name) or {}).get("class")
        if klass in counts:
            counts[klass] += 1
    for line in red:
        print("RED  " + line)
    if missing:
        print("NOTE the fixture names %d option(s) this mpv lacks: %s" % (len(missing), " ".join(missing)))
    print("mpv option guard: %d options classified (%s) against %s%s"
          % (sum(counts.values()), ", ".join("%s %d" % (k, counts[k]) for k in CLASSES),
             (fixture.get("mpv") or {}).get("version", "?"), ff_note))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
