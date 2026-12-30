"""Lane 2 of the accessibility harness: the hosts and states the prototype
never reached -- the bar widget, the Xtream form, first run, the banner, an
active query and 10,000 channels.

Every assertion here is about what a screen-reader user would HEAR. None of
them greps our own source (CLAUDE.md rule 14); each one either reads the real
AT-SPI sink or asks the shipping Model.js what the answer should be (rule 12).

The oracles are the ruled tables, not the implementation:
  docs/UX.md 7.1, 7.2                  guide and bar roles/names, no colour-only
  docs/UX-SOURCES.md 7.1               form roles/names
  docs/M2-03-CHANNEL-NUMBERS.md 8.1    the bar and row rows that amend UX.md 7.1
  docs/ARCHITECTURE.md:478 (R7)        the three bar glyph codepoints
  CLAUDE.md rule 5 + PLAN-NEXT decision 7   the unconsented credential sinks

Check ids live HERE and nowhere else; a report cites a run of this file, so
there is no id a human is expected to copy between documents (rule 13).
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import walk as walker

HERE = os.path.dirname(os.path.abspath(__file__))
# The generated tree is a BUILD ARTIFACT, not source: it holds a copy of the
# host UI kit and a transformed copy of Guide.qml, both regenerated on every
# run. It must not land inside the repo, and it must not be shared between
# concurrent runs -- a shared directory written by two lanes at once already
# produced one reading that was green only because a mutation had been
# overwritten. Override with A11Y_TREE when you want to keep one to inspect.
TREE = os.environ.get("A11Y_TREE") or os.path.join(
    os.environ.get("TMPDIR", "/tmp"), "omarchy-iptv-a11y-tree")
REPO = os.environ.get("A11Y_REPO") or os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

# The fixture's fake credentials, mirroring host_guide.qml. Distinct tokens
# so a leak names the field it came from.
SRV_TOKEN = "SRVTOKEN1"
USER_TOKEN = "USERTOKEN2"
PASS_TOKEN = "PASSTOKEN3"
PLAYLIST_TOKEN = "PLAYTOKEN4"
TOKENS = {SRV_TOKEN: "Xtream server (unmaskable, no eye button)",
          USER_TOKEN: "Xtream username (unmaskable, no eye button)",
          PASS_TOKEN: "Xtream password (echoMode only)",
          PLAYLIST_TOKEN: "saved source playlist URL"}

# R7, docs/ARCHITECTURE.md:478. The document is the oracle, not barGlyph.
R7_GLYPHS = {"idle": 0xF0502, "playing": 0xF0567, "error": 0xF0503}
# M2-06 (ARCHITECTURE-RECORDING.md section 6, on the dev branch): the record
# glyph leads the bar's chain while a recording is live (J976), U+F044A
# nf-md-record, Model.GLYPHS.record.
RECORD_GLYPH = 0xF044A

RESULTS = []


def check(cid, ok, label, detail=""):
    RESULTS.append({"id": cid, "ok": bool(ok), "label": label, "detail": detail})


def id_collisions(results):
    """The ids that name more than one check, each with the labels it carried.

    F-HARNESS-146. The baseline is a set of ids, so an id two different
    checks record cannot say which of them failed. A check graded more than
    once under one id and one label (guide() called twice in a scenario) is
    a repeat, not a collision: the same question asked again.
    """
    labels = {}
    for r in results:
        seen = labels.setdefault(r["id"], [])
        if r["label"] not in seen:
            seen.append(r["label"])
    return sorted((cid, seen) for cid, seen in labels.items() if len(seen) > 1)


def model_says(expr):
    """Ask the SHIPPING model (Model.mjs), so the check never mirrors its logic."""
    src = ('var M = require(%s); process.stdout.write(String(%s));'
           % (json.dumps(os.path.join(REPO, "Model.mjs")), expr))
    return subprocess.check_output(["node", "-e", src]).decode()


def model_try(expr):
    """model_says, or None when the shipping model cannot answer (a name it
    does not export: a red run over older code then fails its checks one by
    one instead of stopping the harness)."""
    try:
        return model_says(expr)
    except subprocess.CalledProcessError:
        return None


# ---------------------------------------------------------------- scenarios

_CACHE = {}


def _scenario(host_qml, scenario_file, name, wait_for):
    # The banner check needs a no-banner tree to compare against, which is
    # the query scenario; without this the same probe is started twice and
    # its run/marker checks are recorded twice under one id.
    if (host_qml, name) in _CACHE:
        return _CACHE[(host_qml, name)]
    open(os.path.join(TREE, scenario_file), "w").write(name + "\n")
    log = os.path.join(HERE, "lane2_%s.log" % name)
    nodes = walker.run(os.path.join(TREE, host_qml), TREE, None,
                       log_path=log, wait_for=wait_for)
    settle = walker.LAST.get("settle") or {}
    marker = walker.LAST.get("marker") or {}
    if nodes is None:
        check("L2-RUN-" + name, False, "scenario %s produced no AT-SPI tree at all" % name)
        return [], {}
    # A tree that never stopped moving was graded mid-build; say so instead
    # of quietly trusting it.
    check("L2-RUN-" + name, settle.get("settled", False),
          "scenario %s: the tree settles within the poll budget" % name,
          settle.get("gave_up_reason", ""))
    if wait_for:
        check("L2-MARK-" + name, marker.get("found", False),
              "scenario %s: the probe reported its own final state" % name,
              "marker %r not seen in %.1fs" % (wait_for, marker.get("elapsed_s", 0)))
    _CACHE[(host_qml, name)] = (nodes, readbacks(log))
    return _CACHE[(host_qml, name)]


# D-A11Y-13 (2026-12-03): a staged scenario (`reshow`, and since F-HARNESS-144
# `srcshow`) is walked once per stage: {name: ({stage: nodes}, readbacks)}.
_STAGED = {}
RESHOW_STAGES = ("deep", "sources", "back1", "form", "back2", "wall", "back3", "wallscope", "back4")


def guide_staged(name, stages):
    if name in _STAGED:
        return _STAGED[name]
    open(os.path.join(TREE, "scenario2.txt"), "w").write(name + "\n")
    log = os.path.join(HERE, "lane2_%s.log" % name)
    per, reports = walker.run_stages(os.path.join(TREE, "host2.qml"), TREE, stages, log,
                                     os.path.join(TREE, "stageack.txt"))
    check("L2-RUN-" + name, all((reports.get(st) or {}).get("settled") for st in stages),
          "scenario %s: every stage's tree settles within the poll budget" % name,
          "%r" % dict((st, (reports.get(st) or {}).get("settled")) for st in stages))
    check("L2-MARK-" + name, all((reports.get(st) or {}).get("marker") for st in stages),
          "scenario %s: the probe reported every stage" % name,
          "%r" % dict((st, (reports.get(st) or {}).get("marker")) for st in stages))
    for st in stages:
        check_tree_size("%s-%s" % (name, st), per.get(st))
    _STAGED[name] = (per, readbacks(log))
    return _STAGED[name]


def readbacks(log_path):
    """Everything the probe printed about its own state, by tag."""
    out = {}
    try:
        data = open(log_path, "rb").read().decode("utf-8", "replace")
    except OSError:
        return out
    for line in data.splitlines():
        for key in ("PROBE_READBACK {", "BAR_READBACK {"):
            if key in line:
                payload = json.loads(line.split(key[:-1], 1)[1])
                out[payload.get("tag", "BAR")] = payload
    return out


def bar(name):
    nodes, rb = _scenario("barhost.qml", "barscenario.txt", name, "BAR_HOST_READY")
    check_tree_size("bar-" + name, nodes)
    return nodes, rb


# D-A11Y-7. The tree this harness grades can COLLAPSE without a single check
# turning red, and it did: when the guide's window moved behind a Loader
# (be7fc3c) the probe copy's contentItem became 0x0, cardHeight computed to
# -10, both ListViews lost their viewport, and the suite went on reporting 63
# of 64 green over a tree holding one channel row and no group entries at all.
# The 10,000-channel scenario became the same size as the 3-channel one.
#
# That is the same failure L2-FIDELITY exists to prevent, one level down: a
# green run over a tree that is not the thing we meant to grade LOOKS like
# proof. So every guide scenario now carries a floor on its own size.
#
# FLOORS, not equalities. A tree may legitimately GAIN nodes -- these counts
# each rose by one between 2026-09-15 and 2026-09-22 and nobody noticed,
# which is exactly why an equality would be edited away rather than believed.
# It may not lose them. Raise a floor when a scenario grows; never lower one
# to make a run green.
# Round 4d (2026-11-12): every scenario's measured size, which is its
# ceiling (TREE_CEIL, below) and, for the scenarios round 4d added, its
# floor too.
TREE_CEIL_4D = {
    "bar-idle": 3, "bar-playing": 3, "bar-error": 3, "firstrun": 14, "banner": 18, "query": 15,
    "querynomatch": 15, "scale10k": 34, "xtream": 20, "addtyped": 21, "editstored": 20,
    "sourcesrow": 18, "removelabel": 19, "srvtyped": 20, "srvpasted": 20, "editlabel": 19,
    "labelrow": 18, "labelremove": 19, "probing": 21, "probefail": 21, "rbcolon": 20, "rbpass": 20,
    "rbfeffrow": 19, "rbnbsp": 19, "rbfeffguide": 17, "rbdotted": 21, "rbdottedfail": 21,
    "rvpaste": 20, "rvpaste2": 20, "rvparen": 19, "rvfrsrc": 13, "wall": 11,
}
# Round 4e (D-SINK-98 I1-I3, D-A11Y-12 I8/I9, 2026-11-12, the lead's call
# under the owner's standing authority of 2026-11-09): the reviews'
# scenarios, each at the size measured on its first run in a nested headless
# cage -- the encoded label pasted, stored and edited; the stored labels
# whose host/path ends in punctuation and whose `//` follows the host; the
# Keys, Tracks and Programme panels open over the list, and Keys over the
# wall (the still-on-bus review measured 144, 21, 20 and 138 on 095f33f,
# each three tiles fewer than on c00be80). rvfrsrc's row is a Model.sourceView
# view since round 4e (I9), one node as before.
TREE_CEIL_4E = {
    "rvpct": 20, "rvpctrow": 19, "rvpctedit": 20, "rvcore": 19, "rvdslash": 19,
    "rvhelp": 144, "rvtracks": 21, "rvdetail": 20, "wallhelp": 138,
}

TREE_FLOOR = {
    # Round 4d (D-A11Y-12, 2026-11-12, the lead's call under the owner's
    # standing authority of 2026-11-09): every floor below is re-levelled to
    # the size measured that day, LOWER than round 4c's, because the round
    # took the hidden channel wall's tiles off the bus (F7) and for no other
    # reason. Measured by dumping each scenario's node list on c00be80 and on
    # this tree: the lists differ by the wall's re-parented tiles alone --
    # three in every scenario with the three-channel fixture and a channel
    # list, one in query (one row matches), twenty-one in scale10k, none in
    # firstrun and querynomatch -- with none added and none moved. Round 4c's
    # floors were 14, 21, 16, 15, 55, 23, then 24, 23, 21, 22, 23, 23, 22,
    # 21, 22, 24, 24, and 23, 23, 22, 22, 20, 24, 24 for its own scenarios.
    "firstrun": 14,
    "banner": 18,
    "query": 15,
    "querynomatch": 15,
    "scale10k": 34,
    "xtream": 20,
    "addtyped": 21,
    "editstored": 20,
    "sourcesrow": 18,
    "removelabel": 19,
    "srvtyped": 20,
    "srvpasted": 20,
    "editlabel": 19,
    "labelrow": 18,
    "labelremove": 19,
    "probing": 21,
    "probefail": 21,
    "rbcolon": 20,
    "rbpass": 20,
    "rbfeffrow": 19,
    "rbnbsp": 19,
    "rbfeffguide": 17,
    "rbdotted": 21,
    "rbdottedfail": 21,
    # Round 4d's own scenarios, at their first run (2026-11-12).
    "rvpaste": TREE_CEIL_4D["rvpaste"],
    "rvpaste2": TREE_CEIL_4D["rvpaste2"],
    "rvparen": TREE_CEIL_4D["rvparen"],
    "rvfrsrc": TREE_CEIL_4D["rvfrsrc"],
    "wall": TREE_CEIL_4D["wall"],
}
TREE_FLOOR.update(TREE_CEIL_4E)

# F-HARNESS-106's sibling, round 4d (D-A11Y-12, the lead's call under the
# owner's standing authority of 2026-11-09): a CEILING beside every floor.
# The floor catches a tree that collapsed; nothing caught one that GREW, and
# D-A11Y-12 is exactly nodes the guide does not show coming back: the
# review's bus mutant that put the closed Programme panel's seven labels
# back grew every scenario by seven nodes and left the whole run green. Each
# ceiling is the size measured on 2026-11-12 on the tree that took the
# wall's hidden tiles and the hidden form fields off the bus (round 4d, F5
# and F7). A ceiling is raised only with the node it admits named in the
# commit, never to make a run green.
TREE_CEIL = dict(TREE_CEIL_4D)
TREE_CEIL.update(TREE_CEIL_4E)

# F-HARNESS-143, D-A11Y-13 and D-A11Y-16 (2026-12-03): the probe's guide window
# is SHOWN, so Qt lays its item views out as a screen does, and the guide's
# item views hold no delegate while hidden. Every guide scenario's floor and
# its ceiling are re-levelled to the size measured that day in a nested
# headless cage, by diffing each scenario's node list against the run on
# 6ab3c63 with the never-shown window (the investigation's R01, 337 checks on
# baseline):
# - the group column leaves the bus wherever it is hidden: its `Groups` list,
#   `Favorites, 1 channel`, `All, 3 channels`, the `GROUPS` heading, `UK, 2
#   channels` and `Sport, 1 channel` in the 26 Sources and form scenarios with
#   channels (each 6 fewer); the empty `Groups` list in firstrun, rvfrsrc,
#   wall and wallhelp (each 1 fewer). A floor falls for those alone.
# - the shown window realises what the hidden one did not: rvtracks' Tracks
#   panel lists all four of its nodes, adding the `Subtitles` heading, `None
#   reported` and `Off, subtitles, selected, 1 of 1`, each showing (21 -> 24);
#   scale10k's list realises `Channel 10, row 11 of 10,000`, showing, and two
#   rows of its cache buffer below the viewport, rows 12 and 13, on the bus
#   and not showing, as Qt leaves a row its refill made until the view's next
#   layout culls it (34 -> 37).
# - every other scenario is the size it was, node for node.
# Against the same harness on 6ab3c63's guide with the window shown (P15
# against P19, the kept node dumps compared as multisets), every scenario
# but the re-show scenario's returns differs only by hidden nodes removed,
# none added. Those returns add nodes: reshow-back1, -back2 and -back3 each
# add D-A11Y-18's cache rows -- rows 41 and 42 showing, rows 43 and 44 not
# showing -- which 6ab3c63's list, laid out again since, had culled; and
# reshow-back4 is D-A11Y-17's reveal, the column holding G09 to G20 where
# 6ab3c63's holds G28 to G39 (with G28 left on the bus, not showing,
# D-A11Y-18). The re-show scenario's stages are new and enter at their
# first measured sizes.
TREE_SHOWN_143 = {
    "firstrun": 13, "banner": 18, "query": 15, "querynomatch": 15, "scale10k": 37, "xtream": 14,
    "addtyped": 15, "editstored": 14, "sourcesrow": 12, "removelabel": 13, "srvtyped": 14, "srvpasted": 14,
    "editlabel": 13, "labelrow": 12, "labelremove": 13, "probing": 15, "probefail": 15, "rbcolon": 14,
    "rbpass": 14, "rbfeffrow": 13, "rbnbsp": 13, "rbfeffguide": 17, "rbdotted": 15, "rbdottedfail": 15,
    "rvpaste": 14, "rvpaste2": 14, "rvparen": 13, "rvfrsrc": 12, "wall": 10,
    "rvpct": 14, "rvpctrow": 13, "rvpctedit": 14, "rvcore": 13, "rvdslash": 13,
    "rvhelp": 144, "rvtracks": 24, "rvdetail": 20, "wallhelp": 137,
    "reshow-deep": 46, "reshow-sources": 12, "reshow-back1": 47, "reshow-form": 14, "reshow-back2": 47,
    "reshow-wall": 32, "reshow-back3": 47, "reshow-wallscope": 26, "reshow-back4": 46,
}
TREE_FLOOR.update(TREE_SHOWN_143)
TREE_CEIL.update(TREE_SHOWN_143)
# F-HARNESS-144 (2026-12-11): the second staged scenario's five stages enter
# at their first measured sizes, the same in every run of that day (the
# scenario alone twice, the whole probe twice).
TREE_SRCSHOW_144 = {
    "srcshow-deep": 20, "srcshow-formkept": 14, "srcshow-backkept": 23, "srcshow-formgrown": 14,
    "srcshow-backgrown": 24,
    # F-HARNESS-107: the sixth stage and the second banner, as first measured.
    "srcshow-addrow": 19, "bannerepg": 18,
}
TREE_FLOOR.update(TREE_SRCSHOW_144)
TREE_CEIL.update(TREE_SRCSHOW_144)
# D-SRC-78 (lane C of keep18100, 2026-12-13): the repair scenes enter at
# their first measured sizes, the same in the group run and the dump run of
# that day.
TREE_REPAIR_78 = {
    "repairrow": 13, "repairedit-edit": 14, "repairedit-revealed": 14, "repairremove": 14,
    "repairhead": 13, "epgrepairbanner": 18, "repairdone": 13, "repairnul": 14,
    # D-SRC-87 (2026-12-18): the three scenes of the repair head's own
    # route, at their first measured sizes (the dsrc87 lane's repair run in
    # a nested cage); `repairhead` stays 13, a renamed node adds none.
    "repairheadxtream": 14, "repairheadsubmit": 13, "repairbeside": 17,
}
TREE_FLOOR.update(TREE_REPAIR_78)
TREE_CEIL.update(TREE_REPAIR_78)
# F-HARNESS-174 (2026-12-24, found by the D-LOGO-28 lane's whole-probe run):
# D-SRC-93 (0faddca9, 2026-12-19) added the keyboard map's `First-run form`
# section, and the Keys panel's two scenes were not measured again: the
# probe is not part of the gate, and it had read 155 against 144 and 148
# against 137 since, on untouched df8864be too. The eleven nodes are that
# section's heading and its five rows, a key and its words each, read by
# name from the run's node dump; nothing else joined either tree. Raised,
# floor and ceiling, to the size measured that day.
TREE_KEYS_174 = {"rvhelp": 155, "wallhelp": 148}
TREE_FLOOR.update(TREE_KEYS_174)
TREE_CEIL.update(TREE_KEYS_174)
# D-LOGO-28 (2026-12-24, the lead's call J715): the logo consent dialog's
# two scenes at their first measured sizes, floor and ceiling: the Sources
# list's twelve nodes and the dialog's one. The host kit's two buttons are
# not on the bus, as under the remove dialog (removelabel, 13).
TREE_CONSENT_28 = {"logosask": 13, "logoscount": 13}
TREE_FLOOR.update(TREE_CONSENT_28)
TREE_CEIL.update(TREE_CONSENT_28)
# M2-06 (lane G, round og): the bar's three recording scenes, floor and
# ceiling at bar-playing's 3 -- the same widget, no node added: the record
# changes the one button's name and the glyph's text, nothing else. INFERRED
# from the widget's tree, not yet measured; the Tracks scene with a live
# recording (rectracks) enters at its first measured size.
TREE_RECORD_G2 = {"bar-recording": 3, "bar-recwaiting": 3, "bar-recnodata": 3}
TREE_FLOOR.update(TREE_RECORD_G2)
TREE_CEIL.update(TREE_RECORD_G2)
# M2-06 (lane G, round og, G3's caged run of 2026-12-29): the bar's three
# scenes measured at 3, as inferred above. The Keys panel's two scenes read
# 159 and 152 against 155 and 148: the four new nodes are the record key's
# row (Model.RECORD_KEY and Model.RECORD_KEY_MEANING, a key and its words)
# in the `Channel list` section and again in `Search`, read by name from the
# run's node dump (lane M's help rows, model/view.mjs); nothing else joined
# either tree. Raised, floor and ceiling, to the size measured. rectracks
# enters at its first measured size, 24 -- rvtracks' 24: the panel's line,
# the refusal sentence included, is a plain Text that publishes no node
# (until round fin: TREE_RECORD_FIN below).
TREE_RECORD_G3 = {"rvhelp": 159, "wallhelp": 152, "rectracks": 24}
TREE_FLOOR.update(TREE_RECORD_G3)
TREE_CEIL.update(TREE_RECORD_G3)
# M2-06 (round fin, D-REC-29, J1135): the panel's line is published now, a
# static-text node whose name is the line drawn, ignored while hidden. So
# rectracks gains one node, the `label` "Stop the recording to change
# tracks", read by name from the caged run's node dump (rectracks against
# rvtracks: that label alone differs); rvtracks, whose line is empty and
# hidden, stays 24. Raised, floor and ceiling, to the size measured.
TREE_RECORD_FIN = {"rectracks": 25}
TREE_FLOOR.update(TREE_RECORD_FIN)
TREE_CEIL.update(TREE_RECORD_FIN)


def check_tree_size(name, nodes):
    n = len(nodes) if nodes else 0
    floor = TREE_FLOOR.get(name)
    if floor is not None:
        check("L2-TREE-%s" % name,
              nodes is not None and n >= floor,
              "%s: the tree is the size a rendered guide produces, not a collapsed one" % name,
              "%d nodes, floor %d -- below the floor means the scenario is grading "
              "a guide that never laid out, and every PASS below it is worthless"
              % (n, floor))
    ceil = TREE_CEIL.get(name)
    if ceil is not None:
        check("L2-CEIL-%s" % name,
              nodes is not None and n <= ceil,
              "%s: the tree holds no node the measured guide did not (D-A11Y-12: a hidden node back on the bus)" % name,
              "%d nodes, ceiling %d" % (n, ceil))


def guide(name):
    nodes, rb = _scenario("host2.qml", "scenario2.txt", name, "PROBE_READBACK_FINAL")
    check_tree_size(name, nodes)
    return nodes, rb


# ---------------------------------------------------------------- helpers

def pick(nodes, role, name):
    return [n for n in nodes if n["role"] == role and n["name"] == name]


# ---- open item 3: cardinality, and name AND value on the SAME node.
#
# `pick` returns a list and every caller tested it for truthiness, so two nodes
# carrying one name passed exactly as one did. A screen reader reads a
# duplicated label as two things to choose between, which is the failure the
# markup exists to prevent, and a swapped label passes both halves of a
# role-and-name check as long as SOMETHING still carries the string.
def exactly_one(nodes, role, name):
    """The node, or None -- and None when there is more than one."""
    hits = pick(nodes, role, name)
    return hits[0] if len(hits) == 1 else None


def check_one(cid, nodes, role, name, label, value=None):
    """Role, name, cardinality and (when ruled) the Value, on ONE node."""
    hits = pick(nodes, role, name)
    if len(hits) != 1:
        check(cid, False, label,
              "expected exactly one %s named %r, found %d" % (role, name, len(hits)))
        return None
    node = hits[0]
    if value is not None and node.get("text") != value:
        check(cid, False, label,
              "the one %s named %r publishes value %r, ruled %r"
              % (role, name, node.get("text"), value))
        return node
    check(cid, True, label, "one %s, name %r%s"
          % (role, name, "" if value is None else ", value %r" % value))
    return node


# ---- open item 2: a second, LITERAL witness beside every self-oracled check.
#
# `model_says()` shells out to the repo's Model.js and the tree instantiates a
# byte-identical copy of that same file, so those checks are `Model.f(x) ==
# Model.f(x)` in two processes. They prove the JOIN -- that the string became a
# node -- which the 17 unit assertions never did, and they can never disagree
# about the WORDS. Measured: rewriting Model.js so the bar said "nothing on"
# and "tv broke" left the whole run at its exact documented baseline.
#
# These literals come from the ruled table, docs/UX.md 7.1 and M2-03 8.1. They
# are the second witness, and `check_ruled` fails if the bus and the table
# disagree OR if the composer and the table do.
RULED = {
    # docs/UX.md 7.1 "Bar widget"
    "bar.idle": "IPTV, idle",
    "bar.playing": "IPTV, playing channel 101, BBC One HD",
    "bar.error": "IPTV, playlist error",
    # PAUSE LIVE TV 2026-09-24: the glyph and tooltip both change for paused,
    # so the announced name must too, or the one user who cannot see the glyph
    # is the one user not told.
    "bar.paused": "IPTV, paused channel 101, BBC One HD",
    # D-A11Y-14 (2026-11-25): with no service the bar says so, as its tooltip
    # does; it said "IPTV, idle". docs/UX.md 7.1 "Bar widget".
    "bar.noservice": "IPTV, service not loaded",
    # M2-06 (section 6, J1094): `, recording` after the state while a
    # recording is live, in each of its phases; no folder.
    "bar.recording": "IPTV, playing channel 101, BBC One HD, recording",
    # docs/UX.md 7.1 "Channel row": `, row N of M` appended last. The row at
    # :953 states the delivered form as `Channel 7, row 8 of 10,000`.
    "row.query": "BBC One HD, row 1 of 1",
    "row.scale": "Channel 0, row 1 of 10,000",
    # docs/UX.md 7.1 "Group entry", thousands separated
    "group.scale": "All, 10,000 channels",
}


def check_ruled(cid, key, heard, composed, label):
    """The bus, the composer and the ruled table must all say one thing.

    Three ways to be red, and they are distinguished in the detail, because a
    composer that drifts from the table is a different defect from a string
    that never reached the bus.
    """
    ruled = RULED[key]
    if composed != ruled:
        check(cid, False, label,
              "Model.js composes %r, docs/UX.md 7.1 rules %r -- the composer "
              "and the table have drifted and the self-oracled check cannot "
              "see it" % (composed, ruled))
        return
    check(cid, heard == ruled, label,
          "heard %r, the ruled table says %r" % (heard, ruled))


def with_role(nodes, role):
    return [n for n in nodes if n["role"] == role]


def leaks(nodes):
    """Every node publishing a fixture credential, on any of the three sinks
    a screen reader can read: the Name, the Description, and the Text (which
    is what AT-SPI calls the accessible Value of an editable control)."""
    found = []
    for n in nodes:
        for field in ("name", "description", "text"):
            value = n.get(field)
            if not value:
                continue
            for tok in TOKENS:
                if tok in value:
                    found.append({"role": n["role"], "node": n.get("name") or "(unnamed)",
                                  "sink": field, "token": tok})
    return found


# ---------------------------------------------------------------- bar widget

def check_bar():
    seen_names = {}
    seen_glyphs = {}
    for state in ("idle", "playing", "error"):
        nodes, rb = bar(state)
        if not nodes:
            continue
        buttons = with_role(nodes, "push button")

        # UX.md 7.1 bar row: ONE control, so a screen reader announces one
        # thing. Two role declarations would be heard as two buttons.
        check("L2-BAR-01-" + state, len(buttons) == 1,
              "bar (%s): the widget publishes exactly one button, not two" % state,
              "found %d: %r" % (len(buttons), [b["name"] for b in buttons]))

        # UX.md 7.1 as amended by M2-03 8.1. The expected string comes from
        # the shipping builder, so this proves the string BECAME A NODE --
        # the join the 17 unit assertions never made.
        if state == "playing":
            expected = model_says('M.barAccessibleName({playing:true,name:"BBC One HD",chno:"101"})')
        elif state == "error":
            expected = model_says('M.barAccessibleName({error:true})')
        else:
            expected = model_says('M.barAccessibleName({})')
        heard = buttons[0]["name"] if buttons else None
        seen_names[state] = heard
        check("L2-BAR-02-" + state, heard == expected,
              "bar (%s): what the user hears is Model.barAccessibleName" % state,
              "heard %r, Model.js says %r" % (heard, expected))
        # Open item 2. The check above is Model.f() == Model.f(); this one
        # brings the ruled table in as a second witness, so rewriting the
        # composer cannot leave the run green.
        check_ruled("L2-BAR-02-" + state + "-LIT", "bar." + state, heard, expected,
                    "bar (%s): and the words are the ones docs/UX.md 7.1 rules" % state)
        # Open item 3: one button, that name, on one node -- a duplicate label
        # is two things for a reader to choose between.
        # F-HARNESS-146: this check was recorded as L2-BAR-04-<state>, the
        # glyph check's id below, so a baseline of ids could not say which
        # of the two had failed. The glyph check keeps the id, which
        # docs/QA-A11Y.md's tables name for it; this one carries -ONE.
        check_one("L2-BAR-04-" + state + "-ONE", nodes, "push button", RULED["bar." + state],
                  "bar (%s): exactly one node carries the ruled name" % state)

        # M2-03 8.1: the number is spoken as "channel 101", never a bare
        # digit string a reader would run together with the name.
        if state == "playing":
            check("L2-BAR-03", "channel 101" in (heard or ""),
                  "bar (playing): the channel number is spoken as 'channel 101'",
                  "heard %r" % heard)

        # R7's visual half, read off the shipping widget's own property
        # rather than grepped out of the source.
        glyph_cp = (rb.get("BAR") or {}).get("glyphCodePoint")
        seen_glyphs[state] = glyph_cp
        check("L2-BAR-04-" + state, glyph_cp == R7_GLYPHS[state],
              "bar (%s): R7 glyph is U+%04X" % (state, R7_GLYPHS[state]),
              "widget reports U+%04X" % glyph_cp if glyph_cp else "no readback")

        # A Nerd Font codepoint handed to a screen reader is noise. Nothing
        # in the bar's tree may carry one as its name or its value.
        pua = [n for n in nodes
               for v in (n.get("name"), n.get("text"))
               if v and any(0xE000 <= ord(c) <= 0xF8FF or 0xF0000 <= ord(c) <= 0xFFFFD
                            for c in v)]
        check("L2-BAR-05-" + state, not pua,
              "bar (%s): no node hands a private-use glyph to a reader" % state,
              "%r" % [(n["role"], n["name"]) for n in pua])

    # UX.md 7.2 / R7: never colour-only. The audible form of that rule is
    # that the three states are TELLABLE APART from the bus alone.
    distinct = len(set(v for v in seen_names.values() if v is not None))
    check("L2-BAR-06", distinct == 3,
          "UX 7.2 / R7: idle, playing and error are three distinct announcements",
          "heard %r" % (seen_names,))
    check("L2-BAR-07", len(set(v for v in seen_glyphs.values() if v)) == 3,
          "R7: the three states carry three distinct glyphs",
          "%r" % (seen_glyphs,))

    # D-A11Y-14: the host hands no service (barhost's "noservice"): the one
    # button says so, from the shipping composer and in the ruled words, and
    # it is not the idle announcement it used to be.
    nodes, rb = bar("noservice")
    if nodes:
        buttons = with_role(nodes, "push button")
        heard = buttons[0]["name"] if buttons else None
        expected = model_says('M.barAccessibleName({serviceMissing:true})')
        check("L2-BAR-08", heard == expected and heard != seen_names.get("idle"),
              "bar (no service): what the user hears is Model.barAccessibleName, not the idle name",
              "heard %r, Model.js says %r, idle was %r" % (heard, expected, seen_names.get("idle")))
        check_ruled("L2-BAR-08-LIT", "bar.noservice", heard, expected,
                    "bar (no service): and the words are the ones docs/UX.md 7.1 rules")


# ---------------------------------------------------------------- recording

def check_record():
    """M2-06 (lane G, round og): the bar and the Tracks panel while a
    recording is live (ARCHITECTURE-RECORDING.md section 6 and 3.3, on the
    dev branch). A group of its own, so check_bar's records are as they were."""
    playing = model_try('M.barAccessibleName({playing: true, name: "BBC One HD", chno: "101"})')
    # Playing with a live recording, in its three phases (barhost's
    # "recording", "recwaiting", "recnodata"). The name is
    # the shipping composer's over the record the host's fake carries, the
    # ruled words beside it; the glyph is the record glyph; and the folder
    # the record names -- which the widget's tooltip shows -- is on no node.
    heard_rec = {}
    for state, phase, fields in (("recording", "recording", ""), ("recwaiting", "waiting", ", waiting: true"),
                                 ("recnodata", "noData", ", noData: true")):
        nodes, rb = bar(state)
        if not nodes:
            continue
        buttons = with_role(nodes, "push button")
        heard = buttons[0]["name"] if len(buttons) == 1 else None
        heard_rec[state] = heard
        expected = model_try('M.barAccessibleName({playing: true, name: "BBC One HD", chno: "101", recording: M.recordView({state: '
                             '"recording", token: "0123456789abcdef0123456789abcdef", seconds: 725, bytes: 880803840, folder: '
                             '"~/Videos/omarchy-iptv", keeperAlive: true%s})})' % fields)
        check("L2-BAR-09-" + state, heard == expected and expected is not None,
              "bar (%s): what the user hears while a recording is live is Model.barAccessibleName with the record, "
              "on the one button" % state,
              "heard %r, Model.mjs says %r, %d buttons" % (heard, expected, len(buttons)))
        check_ruled("L2-BAR-09-" + state + "-LIT", "bar.recording", heard, expected,
                    "bar (%s): and the words end `, recording` (section 6, J1094)" % state)
        back = rb.get("BAR") or {}
        check("L2-BAR-10-" + state, back.get("glyphCodePoint") == RECORD_GLYPH and back.get("recordPhase") == phase,
              "bar (%s): the widget reads the record as `%s` and its glyph is the record glyph U+%04X (J976)"
              % (state, phase, RECORD_GLYPH),
              "read back phase %r, glyph %s" % (back.get("recordPhase"),
                                                "U+%04X" % back["glyphCodePoint"] if back.get("glyphCodePoint") else None))
        on_bus = [(n["role"], n.get("name")) for n in nodes
                  for v in (n.get("name"), n.get("description"), n.get("text")) if v and "Videos" in v]
        check("L2-BAR-11-" + state, not on_bus and "~/Videos/omarchy-iptv" in (back.get("tooltip") or ""),
              "bar (%s): the recordings folder, which the tooltip shows, is on no node of the bus (section 6: "
              "the accessible name carries no folder)" % state,
              "on the bus %r; tooltip holds it: %r" % (on_bus, "~/Videos/omarchy-iptv" in (back.get("tooltip") or "")))
    if heard_rec:
        check("L2-BAR-12", all(h is not None and h != playing for h in heard_rec.values()),
              "R7 (M2-06): a live recording is heard, not only seen -- each recording announcement differs from "
              "the plain playing one",
              "recording %r, playing %r" % (heard_rec, playing))
    check_record_tracks()


# ---------------------------------------------------------------- guide states

def check_firstrun():
    nodes, rb = guide("firstrun")
    if not nodes:
        return
    # UX-SOURCES 7.1 "Form column": first run is named `Set up a playlist`.
    check("L2-FR-01", pick(nodes, "dialog", "Set up a playlist"),
          "first run: the screen a new user lands on is a Dialog named 'Set up a playlist'",
          "dialogs on the bus: %r" % [n["name"] for n in with_role(nodes, "dialog")])

    # UX-SOURCES 7.1 "Playlist field". Role, name AND value: the value is
    # empty because nothing has been typed, and a reader must be told the
    # box is empty rather than read a placeholder as if it were content.
    field = pick(nodes, "text", "Playlist URL or path")
    check("L2-FR-02", field,
          "first run: the one field that matters is an EditableText named 'Playlist URL or path'")
    if field:
        check("L2-FR-03", field[0].get("text") == "",
              "first run: the empty field reads as empty, not as its placeholder",
              "value %r" % shown(field[0].get("text")))

    # UX-SOURCES 7.1 "Buttons": the first-run verb is Load, not Save.
    check("L2-FR-04", pick(nodes, "push button", "Load"),
          "first run: the submit button is announced as 'Load'",
          "buttons: %r" % [n["name"] for n in with_role(nodes, "push button")])


def check_banner():
    nodes, rb = guide("banner")
    if not nodes:
        return
    late = rb.get("LATE") or {}
    expected = late.get("bannerText", "")
    # UX.md 7.1 "Banner": AlertMessage carrying the banner text.
    alerts = [n for n in with_role(nodes, "alert message") if n["name"] == expected]
    check("L2-BAN-01", expected != "" and alerts,
          "banner: the failure a user must act on is an AlertMessage carrying its text",
          "expected %r, alert names on the bus: %r"
          % (shown(expected), [shown(n["name"]) for n in with_role(nodes, "alert message")]))

    # UX.md 7.1 "Footer status": StaticText, and the two channels a reader
    # can use for it must agree.
    footer = [n for n in with_role(nodes, "label") if n["name"] == late.get("footerStatusText")]
    check("L2-BAN-02", late.get("footerStatusText") and footer,
          "banner: the footer status reaches the bus as a StaticText",
          "expected %r" % shown(late.get("footerStatusText")))
    # UX.md 7.2: cached / offline is carried by FOOTER WORDS, not by a tint.
    # (An earlier version of this check compared the footer node's name with
    # its AT-SPI Text and was tautological: measured on this Qt, a
    # StaticText's published Text IS its accessible name, while an
    # EditableText's is its own `text`. Rule 11's mutation pass caught it --
    # the mutation that emptied the footer's `text` changed nothing on the
    # bus. See lane 2's note on CLAUDE.md rule 5.)
    heard = late.get("footerStatusText") or ""
    healthy, hrb = guide("query")
    healthy_heard = ((hrb.get("LATE") or {}).get("footerStatusText")) or ""
    check("L2-BAN-03", "offline" in heard and "cached" in heard
          and "offline" not in healthy_heard,
          "banner: a reader is told in words that the data is stale, and is "
          "not told so when it is fresh",
          "stale footer %r vs healthy footer %r" % (shown(heard), shown(healthy_heard)))

    # CLAUDE.md rule 5: the banner is built from a service failure reason and
    # the footer from cache state; neither may carry a provider URL.
    found = leaks(nodes)
    check("L2-BAN-04", not found,
          "banner: no provider credential rides along on the failure text",
          "%r" % found)

    # The differential half. Without it "an AlertMessage exists" would pass
    # on a guide with no banner at all, which is how a role-and-name grep
    # passes over everything.
    quiet, qrb = guide("query")
    qnames = [n["name"] for n in with_role(quiet, "alert message")]
    check("L2-BAN-05", expected not in qnames,
          "banner: with nothing wrong, the banner announces nothing",
          "alert names with no failure: %r" % qnames)

    # F-HARNESS-107: the second banner. One banner scenario cannot tell a
    # banner node that carries the banner's text from one that carries the
    # playlist failure's words whatever is wrong: the mutant that wrote those
    # words into the node as a constant turned only L2-FIDELITY red. A guide
    # refresh that failed over a healthy playlist has words of its own.
    epg, erb = guide("bannerepg")
    elate = erb.get("LATE") or {}
    epg_text = elate.get("bannerText", "")
    epg_alerts = [n["name"] for n in with_role(epg, "alert message")]
    check("L2-BAN-06", elate.get("bannerKind") == "epgError" and epg_text != "" and epg_text != expected
          and epg_alerts == [epg_text],
          "banner: a guide refresh that failed is announced once, in its own words, not the playlist failure's",
          "kind %r, expected %r, alert names on the bus: %r"
          % (elate.get("bannerKind"), shown(epg_text), [shown(n) for n in epg_alerts]))
    check("L2-BAN-07", not leaks(epg),
          "banner: no provider credential rides along on the guide failure's text",
          "%r" % leaks(epg))


def check_query():
    nodes, rb = guide("query")
    if not nodes:
        return
    late = rb.get("LATE") or {}
    typed = late.get("query")
    # UX.md 7.1 "Search line": role, name, and description = current query.
    line = pick(nodes, "text", "Search channels")
    check("L2-Q-01", line,
          "query: the search line is an EditableText named 'Search channels'")
    if line:
        # The VALUE is the half a role-and-name check never reaches: a
        # reader asked "what is in this box" must be told the query, not the
        # placeholder, or the user is told the box is empty while it is not.
        check("L2-Q-02", line[0].get("text") == typed,
              "query: the field reads back what was typed, not the placeholder",
              "value %r, typed %r" % (line[0].get("text"), typed))
        check("L2-Q-03", line[0].get("description") == typed,
              "query: UX 7.1's description = current query holds on the bus",
              "description %r" % line[0].get("description"))

    # UX.md 7.1 "Channel row": the surviving row is announced by the name
    # Model.rowAccessibleName builds, with its position in the FILTERED set.
    expected_row = model_says(
        'M.rowAccessibleName({name:"BBC One HD", rowIndex:0, rowCount:1})')
    check("L2-Q-04", pick(nodes, "list item", expected_row),
          "query: the matching row is announced with its place in the filtered list",
          "expected %r, rows heard: %r"
          % (expected_row, [n["name"] for n in with_role(nodes, "list item")]))
    heard_row = exactly_one(nodes, "list item", expected_row)
    check_ruled("L2-Q-04-LIT", "row.query", heard_row["name"] if heard_row else None,
                expected_row,
                "query: and the row's words are the ones docs/UX.md 7.1 rules")
    # Open item 3. One row carries it: the filtered set holds one channel, so
    # two nodes with this name would mean the list rendered it twice.
    check_one("L2-Q-06", nodes, "list item", RULED["row.query"],
              "query: exactly one list item carries the surviving row's name")

    # The no-match state, which is the one a user cannot see coming.
    empty, erb = guide("querynomatch")
    elate = erb.get("LATE") or {}
    rows = [n for n in with_role(empty, "list item")
            if n["name"] and "row " in n["name"]]
    said = [n["name"] for n in empty
            if n["name"] and elate.get("query", "") in n["name"] and n["role"] != "text"]
    check("L2-Q-05", elate.get("rowCount") == 0 and (rows or said),
          "query: when nothing matches, SOMETHING on the bus says so",
          "rowCount %r, rows heard %d, nodes naming the query: %r"
          % (elate.get("rowCount"), len(rows), said))


def check_scale():
    nodes, rb = guide("scale10k")
    if not nodes:
        return
    # UX.md 7.1 "Channel list" and "Group entry", at the size the budget in
    # CLAUDE.md rule 7 is written for.
    check("L2-SC-01", pick(nodes, "list", "Channels in All"),
          "10,000 channels: the channel list is still a named List",
          "lists: %r" % [n["name"] for n in with_role(nodes, "list")])

    expected_group = "All, " + model_says('M.pluralChannels(10000)')
    check("L2-SC-02", pick(nodes, "list item", expected_group),
          "10,000 channels: the group entry counts in words, thousands separated",
          "expected %r" % expected_group)
    heard_group = exactly_one(nodes, "list item", expected_group)
    check_ruled("L2-SC-02-LIT", "group.scale",
                heard_group["name"] if heard_group else None, expected_group,
                "10,000 channels: and the count is worded as docs/UX.md 7.1 rules")
    check_one("L2-SC-05", nodes, "list item", RULED["group.scale"],
              "10,000 channels: exactly one node is the All group entry")

    expected_row = model_says(
        'M.rowAccessibleName({name:"Channel 0", rowIndex:0, rowCount:10000})')
    check("L2-SC-03", pick(nodes, "list item", expected_row),
          "10,000 channels: a row still carries 'row N of 10,000', the only "
          "position an AT can get from a virtualised list",
          "expected %r" % expected_row)
    heard_first = exactly_one(nodes, "list item", expected_row)
    check_ruled("L2-SC-03-LIT", "row.scale",
                heard_first["name"] if heard_first else None, expected_row,
                "10,000 channels: and the position is worded as docs/UX.md 7.1 rules")
    check_one("L2-SC-06", nodes, "list item", RULED["row.scale"],
              "10,000 channels: exactly one node is row 1, however many are realised")

    rows = [n for n in with_role(nodes, "list item") if ", row " in (n["name"] or "")]
    check("L2-SC-04", 0 < len(rows) < 10000,
          "10,000 channels: virtualisation is visible on the bus and bounded",
          "%d rows realised" % len(rows))


# ---------------------------------------------------------------- xtream form

def check_xtream():
    nodes, rb = guide("xtream")
    if not nodes:
        return
    early, late = rb.get("EARLY") or {}, rb.get("LATE") or {}

    # UX-SOURCES 7.1: the form, and the three fields decision 7 is about.
    check("L2-XT-01", pick(nodes, "dialog", "Add Xtream login"),
          "xtream: the form is a Dialog named 'Add Xtream login'",
          "dialogs: %r" % [n["name"] for n in with_role(nodes, "dialog")])
    server = pick(nodes, "text", "Server URL")
    user = pick(nodes, "text", "Username")
    check("L2-XT-02", server, "xtream: the server field is named 'Server URL'")
    check("L2-XT-03", user, "xtream: the username field is named 'Username'")
    # The amended password row: the label arrives through the description,
    # because a passwordEdit field publishes no name on this Qt.
    pwd = [n for n in nodes if n.get("description") == "Password"]
    check("L2-XT-04", pwd,
          "xtream: the password field carries its label (decision 5, shipped)",
          "descriptions: %r" % [n.get("description") for n in with_role(nodes, "text")])

    # ---- decision 7: the UNCONSENTED sinks --------------------------------
    # No reveal, no eye button, no user action beyond typing. Nothing here
    # says anything about what a deliberately revealed field may publish;
    # decision 8 is unanswered and this lane does not pre-empt it.
    found = leaks(nodes)
    by_token = {}
    for f in found:
        by_token.setdefault(f["token"], []).append("%s/%s" % (f["role"], f["sink"]))

    check("L2-XT-05", SRV_TOKEN not in by_token,
          "decision 7: the provider login pasted into the unmaskable Server "
          "field does not reach the accessibility bus",
          "published on %r" % by_token.get(SRV_TOKEN))
    check("L2-XT-06", USER_TOKEN not in by_token,
          "decision 7: the Xtream username does not reach the accessibility bus",
          "published on %r" % by_token.get(USER_TOKEN))
    check("L2-XT-07", PASS_TOKEN not in by_token,
          "decision 7: the Xtream password does not reach the accessibility bus",
          "published on %r" % by_token.get(PASS_TOKEN))

    # ---- the pairing that stops a data-losing remedy reading as green -----
    # Reading the bus must not change what the user typed. A fix that
    # rebinds a field's text to a masked rendering feeds that rendering back
    # through onTextChanged into the stored value and saves it clean: the
    # credential vanishes from the bus AND from the user's account. Absence
    # of a secret is not success on its own, and these two say so.
    # The probe reports a fingerprint of each field, never the field, so this
    # harness does not become the leak it is looking for.
    check("L2-XT-08", (early.get("digest") == late.get("digest")
                       and bool(late.get("digest"))),
          "the form holds the same values after the bus was read as before it",
          "EARLY digests %r vs LATE digests %r"
          % (early.get("digest"), late.get("digest")))
    intact = late.get("intact") or {}
    check("L2-XT-09", all(intact.get(f) for f in ("server", "username", "password")),
          "the credentials the user typed are still in the form, character for "
          "character -- a fix that empties or masks the STORED value fails here",
          "intact per field: %r, lengths %r" % (intact, late.get("length")))
    # ...and the field must still be findable by the name UX-SOURCES 7.1
    # rules, so "delete the node" is not a way to pass L2-XT-05 either.
    check("L2-XT-10", server and user,
          "the server and username fields are still announced by name in the "
          "same run that the credential check passes")

    # UX-SOURCES 7.1 "Eye button": Accessible.checked MEANS revealed. On the
    # Xtream form nothing is maskable (Model.js:4491 URL_FIELDS), so nothing
    # is revealed, and no eye button may claim otherwise.
    eyes = [n for n in with_role(nodes, "push button")
            if n["name"] in ("Show query", "Hide query")]
    wrong = [n for n in eyes if "checked" in n.get("state_names", [])]
    check("L2-XT-11", not wrong,
          "xtream: no eye button tells a reader the query is revealed when no "
          "field on this form can be masked at all",
          "%d of %d eye buttons publish checked=true" % (len(wrong), len(eyes)))


# ---------------------------------------------------------------- sources form

# D-SINK-97 and D-SINK-98: what the Sources form's address fields and its
# label put on the bus, and every name composed from a label. host_guide.qml
# holds the fixture; its credentials are spelled from `q` and `z` alone, so
# a run of two of either letter on any node's Name, Description or Text is a
# piece of one (nothing else these four scenarios publish holds `qq` or
# `zz`; the querynomatch scenario's own query does, and is not read here).
CRED_RUNS = ("qq", "zz")
TYPED_PREFIX = "http://qqqqqq:zzzzzz"
TYPED_EPG = "http://qqqqqq:zzzzzz@cdn.test/xmltv.php?password=zzzzzz"
STORED_PLAYLIST = "http://qqqqqq:zz#zz@cdn.test/x"
CRED_LABEL = "http://qqqqqq:zzzzzz@cdn.test/get.php"
CLEAN_PLAYLIST = "http://cdn.test/get.php?username=qqqqqq&password=zzzzzz"
ELLIPSIS = "\u2026"
# Round 4b, mirroring host_guide.qml.
SRV_TYPED = "http://qqqqqq:zzzzzz"
SRV_PASTED = "http://qqqqqq:zz#zz@cdn.test:8080/get.php"
EDIT_LABEL = "http:/qqqqqq:zzzzzz@cdn.test/get.php"
EDIT_PLAYLIST = "/cdn.test/live/qqqqqq/zzzzzz/1.ts"
EDIT_EPG = "/home/u/epg.xml"
ROW_LABEL = "qqqqqq:zzzzzz@cdn.test"
TYPO_PLAYLIST = "http://qqqqqq#zzzzzz@cdn.test/x"
HOST_WITHHELD = "[host withheld]"
CRED_RUN_RE = re.compile("[qz]{2,}")


def shown(text):
    """F-HARNESS-106: what a detail line prints of a published string -- the
    text the bus held, with only the fixture's credentials masked: a run of
    two or more q or z, and (round 4c, for the checks outside the Sources
    scenarios that print through it since) the four tokens. It was redact(),
    which rewrites any URL to its host, so a PASS line named a value the bus
    did not hold (L2-SRC-02 printed 'cdn.test' for 'http://****@cdn.test/' and
    an ellipsis); round 4c took its last four callers (L2-FR-03, L2-BAN-01,
    -02 and -03) and the function with them. CLAUDE.md rule 5: this harness's
    own output is a sink too."""
    if text is None:
        return None
    out = CRED_RUN_RE.sub("<cred>", str(text))
    for tok in TOKENS:
        out = out.replace(tok, "<" + tok + " masked>")
    return out


def cred_leaks(nodes):
    # The node is named through shown() (F-HARNESS-106): its name can be the
    # very field that holds the run, and this log is a sink too.
    found = []
    for n in nodes:
        for field in ("name", "description", "text"):
            value = n.get(field) or ""
            if any(run in value for run in CRED_RUNS):
                found.append("%s %r on its %s" % (n["role"], shown(n.get("name") or "(unnamed)"), field))
    return found


def field_node(nodes, name):
    hits = pick(nodes, "text", name)
    return hits[0] if len(hits) == 1 else None


def check_field(cid, nodes, name, value, label):
    """One field node: its Text is `value` and its Description is empty."""
    node = field_node(nodes, name)
    if node is None:
        check(cid, False, label, "expected exactly one text node named %r, found %d"
              % (name, len(pick(nodes, "text", name))))
        return
    text, desc = node.get("text") or "", node.get("description") or ""
    # Printed through shown() (this log is a sink too): the text the bus
    # held, its credential runs masked (F-HARNESS-106); the flags say whether
    # it held one.
    check(cid, node.get("text") == value and not node.get("description"), label,
          "publishes text %r and description %r (credential runs: text %s, description %s), "
          "ruled %r and ''"
          % (shown(text), shown(desc), any(r in text for r in CRED_RUNS),
             any(r in desc for r in CRED_RUNS), shown(value)))


def model_view_json():
    """The view the host builds, asked of the shipping model (rule 12)."""
    return ('M.sourceView({key: "k9", url: %s, epgUrl: "", kind: "http", label: %s, labelCustom: true, '
            'origin: "guide", addedAt: 1788000000, lastUsed: 1788900000, fetchedAt: 1788900000, '
            'channelCount: 3, groupCount: 2}, "k9", 1789000000, "")'
            % (json.dumps(CLEAN_PLAYLIST), json.dumps(CRED_LABEL)))


def check_sources():
    # A playlist URL typed up to its `@`, and an EPG URL typed whole: both
    # are revealed on screen, and the bus says scheme and host or stars.
    nodes, rb = guide("addtyped")
    if nodes:
        late = rb.get("LATE") or {}
        check_field("L2-SRC-01", nodes, "Playlist URL or path", "*" * len(TYPED_PREFIX),
                    "D-SINK-97: a URL typed up to its `@` is heard as stars, one per character, "
                    "with no Description (its username and password were heard)")
        check_field("L2-SRC-02", nodes, "EPG URL, optional", "http://****@cdn.test/" + ELLIPSIS,
                    "D-SINK-97: a whole credentialed URL, typed and revealed, is heard as scheme, "
                    "`****@` and host, with no Description")
        leaked = cred_leaks(nodes)
        check("L2-SRC-03", not leaked,
              "D-SINK-97: nothing in the add form's tree carries a piece of the typed credential",
              "; ".join(leaked))
        intact = late.get("intact") or {}
        check("L2-SRC-04", intact.get("playlist") is True and intact.get("epg") is True,
              "the add form still holds what was typed, character for character",
              "intact per field: %r" % intact)

    # The edit form over a saved source whose userinfo holds a `#` and whose
    # label is a credentialed URL.
    nodes, rb = guide("editstored")
    if nodes:
        late = rb.get("LATE") or {}
        # A value HELD IN THE FORM (sourceForEdit hands it over), not a
        # stored one: the state reader drops a record holding this URL.
        check_field("L2-SRC-05", nodes, "Playlist URL or path", "*" * len(STORED_PLAYLIST),
                    "D-SINK-97: a URL held in the edit form whose userinfo holds an unencoded `#` "
                    "is heard as stars, with no Description (the credential was heard in the "
                    "host position)")
        # Round 4c (E1): the edit form over a label that reads as an address
        # is held from the start, so the field is stars (round 4b: its host).
        check_field("L2-SRC-06", nodes, "Label, optional", "*" * len(CRED_LABEL),
                    "D-SINK-98: the edit form's label field over a credentialed URL is held, and heard as "
                    "stars, one per character")
        leaked = cred_leaks(nodes)
        check("L2-SRC-07", not leaked,
              "D-SINK-97/98: nothing in the edit form's tree carries a piece of the stored credential",
              "; ".join(leaked))
        intact = late.get("intact") or {}
        check("L2-SRC-08", intact.get("playlist") is True and intact.get("label") is True,
              "the edit form still holds the stored values, character for character",
              "intact per field: %r" % intact)

    # The Sources row of a source whose label is a credentialed URL: its own
    # name, and its edit and remove buttons'.
    nodes, rb = guide("sourcesrow")
    if nodes:
        composed = model_says("M.sourceAccessibleName(%s)" % model_view_json())
        row = check_one("L2-SRC-09", nodes, "list item", composed,
                        "D-SINK-98: the Sources row is named by Model.sourceAccessibleName, the label "
                        "said as its host")
        check("L2-SRC-10", composed.startswith("cdn.test, cdn.test, ") and row is not None,
              "D-SINK-98: the row's name opens with the label as its host (a literal witness "
              "beside the composer)", "composed %r" % shown(composed))
        buttons = [n["name"] for n in with_role(nodes, "push button")]
        check("L2-SRC-11", "Edit cdn.test" in buttons and "Remove cdn.test" in buttons,
              "D-SINK-98: the cursor row's edit and remove buttons name the label as its host",
              "push buttons: %r" % [shown(b) for b in buttons])
        check_row_buttons("L2-SRC-15", nodes, "cdn.test")
        leaked = cred_leaks(nodes)
        check("L2-SRC-12", not leaked,
              "D-SINK-98: nothing in the Sources list's tree carries a piece of the label's credential",
              "; ".join(leaked))

    # The remove dialog for that source.
    nodes, rb = guide("removelabel")
    if nodes:
        composed = model_says('M.confirmRemoveMessage(%s, true)' % json.dumps(CRED_LABEL))
        literal = "Remove \u201ccdn.test\u201d? It is the active source; the guide returns to setup."
        check("L2-SRC-13", composed == literal and len(pick(nodes, "dialog", literal)) == 1,
              "D-SINK-98: the remove dialog names the label as its host (the composer, the literal "
              "and the bus agree)",
              "composed %r, dialogs %r" % (shown(composed), [shown(n["name"]) for n in with_role(nodes, "dialog")]))
        leaked = cred_leaks(nodes)
        check("L2-SRC-14", not leaked,
              "D-SINK-98: nothing in the remove dialog's tree carries a piece of the label's credential",
              "; ".join(leaked))

    check_sources_4b()
    check_sources_4c()
    check_sources_4d()
    check_sources_4e()


# D-A11Y-12: a row's Edit and Remove buttons are on the bus only while the
# row shows them, which is the cursor SOURCE row alone. The detail lists the
# AT-SPI states of every such button the bus holds, so a run over code that
# leaves the hidden pairs on the bus records what a reader is told of them.
ROW_BUTTON_RE = re.compile("^(Edit|Remove) ")


def check_row_buttons(cid, nodes, label):
    """`label` None: no row's Edit or Remove button may be on the bus at all
    (round 4c, E3: behind a form the cursor row's pair is hidden too)."""
    found = [n for n in with_role(nodes, "push button") if ROW_BUTTON_RE.match(n.get("name") or "")]
    names = sorted(n["name"] for n in found)
    want = [] if label is None else sorted(["Edit " + label, "Remove " + label])
    check(cid, names == want,
          "D-A11Y-12: only the cursor source row's Edit and Remove buttons are on the bus, not the "
          "hidden pairs of the other rows (`Edit Add source`, `Remove Add Xtream login`)"
          if label is not None else
          "D-A11Y-12: behind a form, no row's Edit or Remove button is on the bus -- the cursor "
          "row's pair is hidden there too",
          "row buttons on the bus: %r" % [(shown(n["name"]), n.get("state_names")) for n in found])


def check_sources_4b():
    # The Xtream server field: typed up to its `@` (stars), pasted whole with
    # a `#` in its userinfo (stars), and the xtream scenario's ordinary
    # credentialed server (scheme, host and port).
    nodes, rb = guide("srvtyped")
    if nodes:
        check_field("L2-SRC-16", nodes, "Server URL", "*" * len(SRV_TYPED),
                    "D-SINK-97: a server URL typed up to its `@` is heard as stars, one per character, "
                    "with no Description")
        leaked = cred_leaks(nodes)
        check("L2-SRC-17", not leaked,
              "D-SINK-97: nothing in the Xtream form's tree carries a piece of the typed server's "
              "credential", "; ".join(leaked))
    nodes, rb = guide("srvpasted")
    if nodes:
        late = rb.get("LATE") or {}
        check_field("L2-SRC-18", nodes, "Server URL", "*" * len(SRV_PASTED),
                    "D-SINK-97: a server URL pasted with a `#` in its userinfo is heard as stars, "
                    "with no Description")
        leaked = cred_leaks(nodes)
        check("L2-SRC-19", not leaked and (late.get("intact") or {}).get("server") is True,
              "D-SINK-97: nothing in the tree carries a piece of the pasted server's credential, and "
              "the form still holds it whole", "; ".join(leaked) or "intact %r" % (late.get("intact"),))
    nodes, rb = guide("xtream")
    if nodes:
        check_field("L2-SRC-20", nodes, "Server URL", "http://prov.example:8080/" + ELLIPSIS,
                    "D-SINK-97: an ordinary credentialed server URL is heard as scheme, host and port "
                    "and the closing character, with no Description")

    # The edit form over a label with its scheme's second `/` deleted, a
    # playlist edited down to a local path holding the credential, and an
    # ordinary local path in the EPG field.
    nodes, rb = guide("editlabel")
    if nodes:
        late = rb.get("LATE") or {}
        check_field("L2-SRC-21", nodes, "Label, optional", "*" * len(EDIT_LABEL),
                    "D-SINK-98: the edit form's label field over a label whose scheme lost a `/` "
                    "(`http:/...`) is held, and heard as stars (round 4c, E1)")
        check_field("L2-SRC-22", nodes, "Playlist URL or path", "*" * len(EDIT_PLAYLIST),
                    "D-SINK-97: a URL edited down to a local path is heard as stars (it was heard whole)")
        check_field("L2-SRC-23", nodes, "EPG URL, optional", "*" * len(EDIT_EPG),
                    "D-SINK-97: an ordinary local path is heard as stars, one per character")
        leaked = cred_leaks(nodes)
        check("L2-SRC-24", not leaked,
              "D-SINK-97/98: nothing in the edit form's tree carries a piece of the credential",
              "; ".join(leaked))
        intact = late.get("intact") or {}
        check("L2-SRC-25", all(intact.get(f) is True for f in ("label", "playlist", "epg")),
              "the edit form still holds the label, the playlist and the EPG, character for character",
              "intact per field: %r" % intact)

    # A saved source whose label has no scheme at all: its row, the row's
    # two buttons, and the remove dialog.
    nodes, rb = guide("labelrow")
    if nodes:
        view = ('M.sourceView({key: "k9", url: %s, epgUrl: "", kind: "http", label: %s, labelCustom: true, '
                'origin: "guide", addedAt: 1788000000, lastUsed: 1788900000, fetchedAt: 1788900000, '
                'channelCount: 3, groupCount: 2}, "k9", 1789000000, "")'
                % (json.dumps(CLEAN_PLAYLIST), json.dumps(ROW_LABEL)))
        composed = model_try("M.sourceAccessibleName(%s)" % view)
        row = check_one("L2-SRC-26", nodes, "list item", composed,
                        "D-SINK-98: a row whose label is `user:pass@host` is named by "
                        "Model.sourceAccessibleName, the label said as its host")
        check("L2-SRC-27", (composed or "").startswith("cdn.test, cdn.test, ") and row is not None,
              "D-SINK-98: and the name opens with the host (a literal witness beside the composer)",
              "composed %r" % shown(composed))
        check_row_buttons("L2-SRC-28", nodes, "cdn.test")
        leaked = cred_leaks(nodes)
        check("L2-SRC-29", not leaked,
              "D-SINK-98: nothing in the Sources list's tree carries a piece of the no-scheme "
              "label's credential", "; ".join(leaked))
    nodes, rb = guide("labelremove")
    if nodes:
        composed = model_try('M.confirmRemoveMessage(%s, true)' % json.dumps(ROW_LABEL))
        literal = "Remove \u201ccdn.test\u201d? It is the active source; the guide returns to setup."
        check("L2-SRC-30", composed == literal and len(pick(nodes, "dialog", literal)) == 1,
              "D-SINK-98: the remove dialog names a no-scheme label as its host",
              "composed %r, dialogs %r" % (shown(composed), [shown(n["name"]) for n in with_role(nodes, "dialog")]))
        leaked = cred_leaks(nodes)
        check("L2-SRC-31", not leaked,
              "D-SINK-98: nothing in the remove dialog's tree carries a piece of the no-scheme "
              "label's credential", "; ".join(leaked))

    # D-SINK-99: a URL the form warns about (R32a), submitted. While its
    # probe runs, and once it fails, the lines the form composes from the
    # probe host name it as withheld; the label's placeholder does too (the
    # probe reports a flag, never the placeholder's text).
    for name, cid, line_expr, literal, what in (
            ("probing", "L2-SRC-32", 'M.formFetchingLine({kind: "url", values: {label: "", playlist: %s, epg: ""}, '
             'probing: true, probeHost: "qqqqqq", probeKind: "url"})' % json.dumps(TYPO_PLAYLIST),
             "Fetching from " + HOST_WITHHELD + ELLIPSIS, "the fetching line"),
            ("probefail", "L2-SRC-35", 'M.formProbeFailureLine({kind: "url", values: {label: "", playlist: %s, epg: ""}, '
             'probing: true, probeHost: "qqqqqq", probeKind: "url"}, "Could not resolve host", "qqqqqq", "")'
             % json.dumps(TYPO_PLAYLIST),
             "Could not resolve host from " + HOST_WITHHELD, "the probe's failure line")):
        nodes, rb = guide(name)
        if not nodes:
            continue
        late = rb.get("LATE") or {}
        composed = model_try(line_expr)
        alerts = [n["name"] for n in with_role(nodes, "alert message")]
        check(cid, composed == literal and alerts.count(literal) == 1,
              "D-SINK-99: %s names the withheld host as `%s`, not the username (the composer, "
              "the literal and the bus agree)" % (what, HOST_WITHHELD),
              "composed %r, alerts %r" % (shown(composed), [shown(a) for a in alerts]))
        nxt = "L2-SRC-%02d" % (int(cid[-2:]) + 1)
        check(nxt, late.get("placeholderWithheld") is True and late.get("placeholderHasRun") is False,
              "D-SINK-99: the label field's placeholder reads `%s` while the form holds the URL" % HOST_WITHHELD,
              "probe readback: placeholderWithheld %r, placeholderHasRun %r, formProbing %r"
              % (late.get("placeholderWithheld"), late.get("placeholderHasRun"), late.get("formProbing")))
        leaked = cred_leaks(nodes)
        check("L2-SRC-%02d" % (int(cid[-2:]) + 2), not leaked,
              "D-SINK-99: nothing in the form's tree carries a piece of the withheld URL's credential",
              "; ".join(leaked))


# Round 4c (D-SINK-98 E1/E2, D-SINK-99 E4, D-A11Y-12 E3/E6), mirroring
# host_guide.qml.
COLON_EDITED = "qqqqqqzzzzzz@cdn.test"
PASS_EDITED = "password=zzzzzz"
DOTTED_PLAYLIST = "http://qqqqqq.test:12#zzzzzz@cdn.test/x"
HIDDEN_PANELS = ("Audio and subtitles", "Programme", "Keys")
FORM_BUTTONS = ("Saved sources, 1", "Use Xtream login instead", "Cancel", "Save", "Load")


def parents(nodes):
    """Each node's parent's index in the pre-order walk (-1 for a root)."""
    out, stack = [], []
    for i, n in enumerate(nodes):
        while stack and nodes[stack[-1]]["depth"] >= n["depth"]:
            stack.pop()
        out.append(stack[-1] if stack else -1)
        stack.append(i)
    return out


def hidden_on_bus(nodes, label, form_open=False, sources_open=False, rb=None, column_hidden=False):
    """E6: the nodes a reader is offered that the guide does not show. In
    the plain guide that is any dialog but the card, the Sources list and its
    rows, a row button, a form button, a closed panel's list or label, the
    channel-number alert, the empty banner, the empty screen title and the
    empty state; with the Sources view open and no form, a form button, a
    dialog but the card, the empty banner and result line, the empty state
    and the search line the Sources title replaces.

    D-A11Y-16 (2026-12-03): and a channel row or tile that is not a child of
    a channel list on the bus -- a hidden view is off the bus, so its
    delegates were re-parented to the card: the wall's tiles in list mode,
    the list's rows on the wall -- or any channel node at all behind Sources
    or a form. With `rb` (the scenario's readback) the list's name is read
    from the guide's copy table. With `column_hidden`, any node of the group
    column (D-A11Y-13).

    Every caller passes `rb` since the review of 56d0f57 (2026-12-03): the
    channel lists' and the column's names come from the guide's copy table
    through it, never from a literal here, and a readback that lacks them is
    itself a finding, so the check goes red rather than matching nothing."""
    out = []
    rb = rb or {}
    prefix = rb.get("channelsPrefix")
    groups_name = rb.get("groupsName")
    if not prefix or not groups_name:
        out.append(("readback", "no channelsPrefix or groupsName: the guide's copy table was not read"))
        prefix = prefix or "\0"
    up = parents(nodes)
    column = set(rb.get("columnEntries") or [])
    for i, n in enumerate(nodes):
        role, name = n["role"], n.get("name") or ""
        if role == "list item" and CHANNEL_ROW_RE.search(name):
            p = nodes[up[i]] if up[i] >= 0 else {}
            under_list = p.get("role") == "list" and (p.get("name") or "").startswith(prefix)
            if sources_open or form_open or not under_list:
                out.append((role, name))
                continue
        if column_hidden and ((role == "list" and name == groups_name)
                              or (role in ("list item", "heading") and name in column)):
            out.append((role, name))
            continue
        if role == "dialog" and name != "IPTV guide" and not form_open:
            out.append(("dialog", name))
        elif role == "push button" and name in FORM_BUTTONS and not form_open:
            out.append(("push button", name))
        elif role == "alert message" and (name.startswith("Entering channel number") or (name == "" and not form_open)):
            out.append(("alert message", name))
        elif role == "heading" and name == "":
            out.append((role, name))
        elif role == "label" and name.startswith("No channels in"):
            out.append((role, name))
        elif sources_open and role == "text" and name == "Search channels":
            out.append((role, name))
        elif role in ("list", "label") and name in HIDDEN_PANELS:
            out.append((role, name))
        elif not sources_open and role == "list" and name == "Sources":
            out.append((role, name))
        elif not sources_open and role == "list item" and (name in ("Add source", "Add Xtream login")
                                                           or name.startswith(label + ", ")):
            out.append((role, name))
        elif not sources_open and role == "push button" and ROW_BUTTON_RE.match(name):
            out.append((role, name))
    return out


def check_sources_4c():
    # E3: behind a form, no row's Edit or Remove button.
    for name, cid in (("addtyped", "L2-SRC-38"), ("editlabel", "L2-SRC-39")):
        nodes, rb = guide(name)
        if nodes:
            check_row_buttons(cid, nodes, None)

    # E6: the plain guide offers no Sources list item, remove dialog, form
    # button or closed panel, and Sources with no form offers no form button.
    nodes, rb = guide("query")
    if nodes:
        found = hidden_on_bus(nodes, "Provider", rb=rb.get("LATE"))
        check("L2-SRC-40", not found,
              "D-A11Y-12: the plain guide puts nothing it does not show on the bus -- no remove dialog, "
              "form or form button, no Sources list or row, no closed panel, no channel-number alert; and "
              "(D-A11Y-16) no channel row or tile off its shown channel list, the hidden wall's tiles among them",
              "hidden nodes on the bus: %r" % [(r, shown(n)) for r, n in found])
    nodes, rb = guide("sourcesrow")
    if nodes:
        found = hidden_on_bus(nodes, "cdn.test", sources_open=True, rb=rb.get("LATE"))
        check("L2-SRC-41", not found,
              "D-A11Y-12: the Sources view with no form open puts no form, form button or closed "
              "dialog on the bus; and (D-A11Y-16) no channel row or tile, which Sources hides", "hidden nodes on the bus: %r" % [(r, shown(n)) for r, n in found])

    # E1: the Label field through the key path (one Backspace on the `:` of
    # a typed `user:pass@host`) and the paste path (the range before
    # `password=` deleted from a pasted query): held, so heard as stars.
    for name, cid, edited, what in (
            ("rbcolon", "L2-SRC-42", COLON_EDITED, "one Backspace on the `:` of a typed `user:pass@host`"),
            ("rbpass", "L2-SRC-44", PASS_EDITED, "the range before `password=` deleted from a pasted query")):
        nodes, rb = guide(name)
        if not nodes:
            continue
        late = rb.get("LATE") or {}
        check_field(cid, nodes, "Label, optional", "*" * len(edited),
                    "D-SINK-98 (round 4c, E1): the Label field after %s is held and heard as stars "
                    "(round 4b heard the credential)" % what)
        leaked = cred_leaks(nodes)
        nxt = "L2-SRC-%02d" % (int(cid[-2:]) + 1)
        check(nxt, not leaked and (late.get("intact") or {}).get("label") is True and late.get("labelHeld") is True,
              "D-SINK-98 (round 4c, E1): nothing in the form's tree carries a piece of the credential, the "
              "field holds the edited label, and the form reports it held",
              "; ".join(leaked) or "intact %r, labelHeld %r" % (late.get("intact"), late.get("labelHeld")))

    # E2: a stored label holding U+FEFF, or U+2028 and U+00A0, inside its
    # token: its row, the row's two buttons and the remove dialog read the
    # host (round 4b split it at JS `\s` and passed it raw).
    for name, cid, label in (
            ("rbfeffrow", "L2-SRC-46", "qqqqqq:zzzzzz\ufeff@cdn.test"),
            ("rbnbsp", "L2-SRC-49", "qqqqqq:\u2028zzzzzz\u00a0@cdn.test")):
        nodes, rb = guide(name)
        if not nodes:
            continue
        view = ('M.sourceView({key: "k9", url: %s, epgUrl: "", kind: "http", label: %s, labelCustom: true, '
                'origin: "guide", addedAt: 1788000000, lastUsed: 1788900000, fetchedAt: 1788900000, '
                'channelCount: 3, groupCount: 2}, "k9", 1789000000, "")'
                % (json.dumps(CLEAN_PLAYLIST), json.dumps(label)))
        composed = model_try("M.sourceAccessibleName(%s)" % view)
        rows = pick(nodes, "list item", composed) if composed else []
        check(cid, (composed or "").startswith("cdn.test, cdn.test, ") and len(rows) == 1,
              "D-SINK-98 (round 4c, E2): the row of a stored label with an invisible or a space character "
              "inside its token is named by Model.sourceAccessibleName with the label as its host",
              "composed %r, rows %d" % (shown(composed), len(rows)))
        dialog = "Remove \u201ccdn.test\u201d? It is the active source; the guide returns to setup."
        buttons = [n["name"] for n in with_role(nodes, "push button") if ROW_BUTTON_RE.match(n.get("name") or "")]
        check("L2-SRC-%02d" % (int(cid[-2:]) + 1),
              sorted(buttons) == ["Edit cdn.test", "Remove cdn.test"] and len(pick(nodes, "dialog", dialog)) == 1,
              "D-SINK-98 (round 4c, E2): its Edit and Remove buttons and the remove dialog name the host",
              "row buttons %r, dialogs %r" % ([shown(b) for b in buttons], [shown(n["name"]) for n in with_role(nodes, "dialog")]))
        leaked = cred_leaks(nodes)
        check("L2-SRC-%02d" % (int(cid[-2:]) + 2), not leaked,
              "D-SINK-98 (round 4c, E2): nothing in the tree carries a piece of that label's credential",
              "; ".join(leaked))

    # E6 with that label stored: the plain guide holds no Sources node at
    # all, so nothing of the label reaches the bus however it reads.
    nodes, rb = guide("rbfeffguide")
    if nodes:
        found = hidden_on_bus(nodes, "cdn.test", rb=rb.get("LATE"))
        leaked = cred_leaks(nodes)
        check("L2-SRC-52", not found and not leaked,
              "D-A11Y-12 (round 4c, E6): the plain guide over a stored credentialed label holds no Sources "
              "node and no piece of the label; and (D-A11Y-16) no channel row or tile off its shown channel list",
              "hidden nodes %r; %s" % ([(r, shown(n)) for r, n in found], "; ".join(leaked)))

    # E4: a dotted username before a later `@`, submitted: the fetching
    # line, and once the probe fails the failure line, name the host as
    # withheld, and so does the label's placeholder.
    for name, cid, literal, what in (
            ("rbdotted", "L2-SRC-53", "Fetching from " + HOST_WITHHELD + ELLIPSIS, "the fetching line"),
            ("rbdottedfail", "L2-SRC-56", "Could not resolve host from " + HOST_WITHHELD, "the probe's failure line")):
        nodes, rb = guide(name)
        if not nodes:
            continue
        late = rb.get("LATE") or {}
        form = ('{kind: "url", values: {label: "", playlist: %s, epg: ""}, probing: true, probeHost: "qqqqqq.test", '
                'probeKind: "url"}' % json.dumps(DOTTED_PLAYLIST))
        composed = model_try("M.formFetchingLine(%s)" % form if name == "rbdotted" else
                             'M.formProbeFailureLine(%s, "Could not resolve host", "qqqqqq.test", "")' % form)
        alerts = [n["name"] for n in with_role(nodes, "alert message")]
        check(cid, composed == literal and alerts.count(literal) == 1,
              "D-SINK-99 (round 4c, E4): for a dotted username before a later `@`, %s names the host as "
              "`%s` (the composer, the literal and the bus agree)" % (what, HOST_WITHHELD),
              "composed %r, alerts %r" % (shown(composed), [shown(a) for a in alerts]))
        check("L2-SRC-%02d" % (int(cid[-2:]) + 1),
              late.get("placeholderWithheld") is True and late.get("placeholderHasRun") is False,
              "D-SINK-99 (round 4c, E4): and the label's placeholder reads `%s`" % HOST_WITHHELD,
              "probe readback: placeholderWithheld %r, placeholderHasRun %r, formProbing %r"
              % (late.get("placeholderWithheld"), late.get("placeholderHasRun"), late.get("formProbing")))
        leaked = cred_leaks(nodes)
        check("L2-SRC-%02d" % (int(cid[-2:]) + 2), not leaked,
              "D-SINK-99 (round 4c, E4): nothing in the form's tree carries a piece of the dotted URL's credential",
              "; ".join(leaked))


# Round 4d (D-SINK-98 F1/F4, D-A11Y-12 F5/F7), mirroring host_guide.qml.
PASTE_NBSP = "http\u00a0://qqqqqq:zz zz@cdn.test/x"
PASTE_SPACE = "qqqqqq:zz zz@cdn.test"
PAREN_LABEL = "Provider (cdn.test:8080/qqqqqq/zzzzzz)"
FORM_FIELDS = ("Label, optional", "Playlist URL or path", "EPG URL, optional", "Server URL", "Username")
# The three channels' tiles and rows, as Model.rowAccessibleName composes
# them with the arguments the wall's tile passes (no number: the fixture
# carries no chnoLabel; channel 2 is a favourite).
WALL_TILES = ("BBC One HD, row 1 of 3", "ITV 1, favorite, row 2 of 3", "Sky Sports Main Event, row 3 of 3")
CHANNEL_ROW_RE = re.compile(", row [0-9,]+ of [0-9,]+$")


def check_sources_4d():
    # F1: a whole credential pasted into an empty Label field that no stored
    # clause reads is held and heard as stars (round 4c heard it raw).
    for name, cid, value, what in (
            ("rvpaste", "L2-SRC-59", PASTE_NBSP, "a credential whose scheme join holds a U+00A0 and whose password holds a space"),
            ("rvpaste2", "L2-SRC-61", PASTE_SPACE, "`user:pass@host` whose password holds a space")):
        nodes, rb = guide(name)
        if not nodes:
            continue
        late = rb.get("LATE") or {}
        check_field(cid, nodes, "Label, optional", "*" * len(value),
                    "D-SINK-98 (round 4d, F1): %s, pasted whole into the Label field, is held and heard as stars "
                    "(round 4c heard it in full)" % what)
        leaked = cred_leaks(nodes)
        check("L2-SRC-%02d" % (int(cid[-2:]) + 1),
              not leaked and (late.get("intact") or {}).get("label") is True and late.get("labelHeld") is True,
              "D-SINK-98 (round 4d, F1): nothing in the form's tree carries a piece of it, the field holds it whole, "
              "and the form reports it held",
              "; ".join(leaked) or "intact %r, labelHeld %r" % (late.get("intact"), late.get("labelHeld")))

    # F4 f: a stored host/path inside parentheses reads as its host in the
    # row, the row's buttons and the remove dialog (round 4c passed it raw).
    nodes, rb = guide("rvparen")
    if nodes:
        view = ('M.sourceView({key: "k9", url: %s, epgUrl: "", kind: "http", label: %s, labelCustom: true, '
                'origin: "guide", addedAt: 1788000000, lastUsed: 1788900000, fetchedAt: 1788900000, '
                'channelCount: 3, groupCount: 2}, "k9", 1789000000, "")'
                % (json.dumps(CLEAN_PLAYLIST), json.dumps(PAREN_LABEL)))
        composed = model_try("M.sourceAccessibleName(%s)" % view)
        rows = pick(nodes, "list item", composed) if composed else []
        check("L2-SRC-63", (composed or "").startswith("cdn.test:8080, cdn.test, ") and len(rows) == 1,
              "D-SINK-98 (round 4d, F4): the row of a stored label whose host/path sits inside parentheses is named "
              "by Model.sourceAccessibleName with the label as its host",
              "composed %r, rows %d" % (shown(composed), len(rows)))
        dialog = "Remove \u201ccdn.test:8080\u201d? It is the active source; the guide returns to setup."
        buttons = [n["name"] for n in with_role(nodes, "push button") if ROW_BUTTON_RE.match(n.get("name") or "")]
        check("L2-SRC-64",
              sorted(buttons) == ["Edit cdn.test:8080", "Remove cdn.test:8080"] and len(pick(nodes, "dialog", dialog)) == 1,
              "D-SINK-98 (round 4d, F4): its Edit and Remove buttons and the remove dialog name the host",
              "row buttons %r, dialogs %r" % ([shown(b) for b in buttons], [shown(n["name"]) for n in with_role(nodes, "dialog")]))
        leaked = cred_leaks(nodes)
        check("L2-SRC-65", not leaked,
              "D-SINK-98 (round 4d, F4): nothing in the tree carries a piece of that label's credential",
              "; ".join(leaked))

    # F5: Sources opened over the first-run form (its saved-sources link):
    # the form is not shown, and no field of it is on the bus.
    nodes, rb = guide("rvfrsrc")
    if nodes:
        late = rb.get("LATE") or {}
        fields = [n for n in with_role(nodes, "text") if (n.get("name") or "") in FORM_FIELDS]
        shown_sources = len(pick(nodes, "heading", "Sources")) == 1 and len(pick(nodes, "list", "Sources")) == 1
        check("L2-SRC-66", shown_sources and not fields,
              "D-A11Y-12 (round 4d, F5): with Sources opened from the first-run form, the Sources view is on the bus "
              "and no field of the form behind it is",
              "Sources shown %r; form fields on the bus %r" % (shown_sources, [(shown(n["name"]), shown(n.get("text"))) for n in fields]))
        found = hidden_on_bus(nodes, "Provider", sources_open=True, rb=late)
        leaked = cred_leaks(nodes)
        check("L2-SRC-67", not found and not leaked and all((late.get("intact") or {}).get(f) is True for f in ("playlist", "epg")),
              "D-A11Y-12 (round 4d, F5): nothing hidden and no piece of the form's credentials is on the bus, and the "
              "form behind Sources still holds both fields whole",
              "hidden %r; %s; intact %r" % ([(r, shown(n)) for r, n in found], "; ".join(leaked), late.get("intact")))

    # F7: the wall's tiles are on the bus only while the wall is shown --
    # not behind Sources or a form, and not in list mode beside the rows --
    # and the wall, shown, keeps each of its tiles once.
    hidden_tiles = {}
    for name in ("sourcesrow", "removelabel", "addtyped", "editstored", "xtream", "rbfeffrow", "rvfrsrc"):
        nodes, rb = guide(name)
        if nodes:
            tiles = [n["name"] for n in with_role(nodes, "list item") if CHANNEL_ROW_RE.search(n.get("name") or "")]
            if tiles:
                hidden_tiles[name] = tiles
    check("L2-SRC-68", not hidden_tiles,
          "D-A11Y-12 (round 4d, F7): behind Sources and every form, no channel tile or row is on the bus",
          "channel nodes on the bus: %r" % hidden_tiles)
    nodes, rb = guide("wall")
    if nodes:
        counts = dict((t, len(pick(nodes, "list item", t))) for t in WALL_TILES)
        walls = pick(nodes, "list", "Channels in All")
        check("L2-WALL-01", all(c == 1 for c in counts.values()) and len(walls) == 1,
              "D-A11Y-12 (round 4d, F7): the wall, shown, is one channel list and keeps each of its three tiles on the "
              "bus exactly once",
              "tiles %r, channel lists %d" % (counts, len(walls)))


# Round 4e (2026-11-12), each the lead's call under the owner's standing
# authority of 2026-11-09, each a finding of the two reviews of round 4d.
PCT_LABEL = "http%3A%2F%2Fqqqqqq%3Azzzzzz%40cdn.test%2Fget.php"
CORE_LABEL = "Server cdn.test/. Login qqqqqq zzzzzz"
DSLASH_LABEL = "cdn.test:8080//qqqqqq.qq/zzzzzz/1.ts"
# The panel each scenario opens, by its dialog's name.
PANELS = (("rvhelp", "L2-PANEL-01", "Keys", "the Keys panel over the list"),
          ("rvtracks", "L2-PANEL-02", "Audio and subtitles", "the Tracks panel over the list"),
          ("rvdetail", "L2-PANEL-03", "Programme", "the Programme panel over the list"),
          ("wallhelp", "L2-PANEL-04", "Keys", "the Keys panel over the wall"))


def stored_row(label, host):
    """The Sources row, its two buttons and the remove dialog of a stored
    label, each named by the shipping model with `host` as the label read."""
    view = ('M.sourceView({key: "k9", url: %s, epgUrl: "", kind: "http", label: %s, labelCustom: true, '
            'origin: "guide", addedAt: 1788000000, lastUsed: 1788900000, fetchedAt: 1788900000, '
            'channelCount: 3, groupCount: 2}, "k9", 1789000000, "")' % (json.dumps(CLEAN_PLAYLIST), json.dumps(label)))
    return model_try("M.sourceAccessibleName(%s)" % view)


def check_stored_label(name, cids, label, host, what):
    nodes, rb = guide(name)
    if not nodes:
        return
    composed = stored_row(label, host)
    rows = pick(nodes, "list item", composed) if composed else []
    buttons = [n["name"] for n in with_role(nodes, "push button") if ROW_BUTTON_RE.match(n.get("name") or "")]
    dialog = "Remove \u201c%s\u201d? It is the active source; the guide returns to setup." % host
    check(cids[0], (composed or "").startswith(host + ", cdn.test, ") and len(rows) == 1
          and sorted(buttons) == ["Edit " + host, "Remove " + host] and len(pick(nodes, "dialog", dialog)) == 1,
          "D-SINK-98 (round 4e, %s): the row of %s is named by Model.sourceAccessibleName with the label as %s, "
          "and its Edit and Remove buttons and the remove dialog name %s" % (what.split(":")[0], what.split(": ", 1)[1], host, host),
          "composed %r, rows %d, buttons %r, dialogs %r" % (shown(composed), len(rows), [shown(b) for b in buttons],
                                                          [shown(n["name"]) for n in with_role(nodes, "dialog")]))
    leaked = cred_leaks(nodes)
    check(cids[1], not leaked, "D-SINK-98 (round 4e, %s): nothing in the tree carries a piece of that label's credential"
          % what.split(":")[0], "; ".join(leaked))


def check_sources_4e():
    # I1: the encoded URL pasted whole into an empty Label field is held.
    nodes, rb = guide("rvpct")
    if nodes:
        late = rb.get("LATE") or {}
        check_field("L2-SRC-69", nodes, "Label, optional", "*" * len(PCT_LABEL),
                    "D-SINK-98 (round 4e, I1): a credential URL percent-encoded whole, pasted into the Label field, "
                    "is held and heard as stars (round 4d heard it in full)")
        leaked = cred_leaks(nodes)
        check("L2-SRC-70", not leaked and (late.get("intact") or {}).get("label") is True and late.get("labelHeld") is True,
              "D-SINK-98 (round 4e, I1): nothing in the form's tree carries a piece of it, the field holds it whole, "
              "and the form reports it held",
              "; ".join(leaked) or "intact %r, labelHeld %r" % (late.get("intact"), late.get("labelHeld")))
    # I1: stored, it reads as its host in the row, its buttons and the dialog.
    check_stored_label("rvpctrow", ("L2-SRC-71", "L2-SRC-72"), PCT_LABEL, "cdn.test",
                       "I1: a stored percent-encoded credential URL")
    # I1: an edit form over it opens held.
    nodes, rb = guide("rvpctedit")
    if nodes:
        late = rb.get("LATE") or {}
        check_field("L2-SRC-73", nodes, "Label, optional", "*" * len(PCT_LABEL),
                    "D-SINK-98 (round 4e, I1): the edit form over that stored label opens held, its Label heard as stars")
        leaked = cred_leaks(nodes)
        check("L2-SRC-74", not leaked and (late.get("intact") or {}).get("label") is True and late.get("labelHeld") is True,
              "D-SINK-98 (round 4e, I1): nothing in the edit form's tree carries a piece of it, and the form holds it whole and held",
              "; ".join(leaked) or "intact %r, labelHeld %r" % (late.get("intact"), late.get("labelHeld")))
    # I2: a host/path whose core loses its path to the trailing run.
    check_stored_label("rvcore", ("L2-SRC-75", "L2-SRC-76"), CORE_LABEL, "cdn.test",
                       "I2: a stored label whose host/path ends in punctuation, its credential in later words")
    # I3: a `//` straight after the host.
    check_stored_label("rvdslash", ("L2-SRC-77", "L2-SRC-78"), DSLASH_LABEL, "cdn.test:8080",
                       "I3: a stored label whose `//` follows its host, a dotted username after it")
    # I9: rvfrsrc's row is the view the shipping model builds.
    nodes, rb = guide("rvfrsrc")
    if nodes:
        composed = model_try(
            'M.sourceAccessibleName(M.sourceView({key: "k1", url: "http://cdn.test/get.php", epgUrl: "", kind: "http", '
            'label: "Provider", labelCustom: true, origin: "guide", addedAt: 1788000000, lastUsed: 1788900000, '
            'fetchedAt: 1788900000, channelCount: 3, groupCount: 2}, "k1", 1789000000, ""))')
        rows = pick(nodes, "list item", composed) if composed else []
        check("L2-SRC-79", (composed or "").startswith("Provider, cdn.test, ") and len(rows) == 1,
              "D-A11Y-12 (round 4e, I9): with Sources opened from the first-run form, its row is the one "
              "Model.sourceView and Model.sourceAccessibleName give for the stored record",
              "composed %r, rows %d" % (shown(composed), len(rows)))
    # I8: the Keys, Tracks and Programme panels, open: the panel is on the
    # bus once, and each channel once -- the list's rows behind a panel over
    # the list, the wall's tiles behind one over the wall -- never a hidden
    # tile beside a row (c00be80 held both).
    for name, cid, panel, what in PANELS:
        nodes, rb = guide(name)
        if not nodes:
            continue
        counts = dict((t, len(pick(nodes, "list item", t))) for t in WALL_TILES)
        panels = pick(nodes, "dialog", panel)
        check(cid, len(panels) == 1 and all(c == 1 for c in counts.values()),
              "D-A11Y-12 (round 4e, I8): with %s, the panel is on the bus once and each channel once" % what,
              "panel dialogs %d, channel nodes %r" % (len(panels), counts))


# M2-06 (lane G, round og; ARCHITECTURE-RECORDING.md 3.3 and section 6, on the
# dev branch): while a recording is live the player lists its tracks and
# refuses to change one, and the Tracks panel says so in one sentence
# (Model.RECORD_TRACKS_REFUSAL). rectracks is rvtracks with a live record and
# the player's list answered.
RECORD_TRACKS_LITERAL = "Stop the recording to change tracks"


def check_record_tracks():
    sentence = model_try("M.RECORD_TRACKS_REFUSAL")
    nodes, rb = guide("rectracks")
    if nodes:
        back = late(rb)
        tracks = back.get("tracks") or {}
        labels = pick(nodes, "label", RECORD_TRACKS_LITERAL)
        check("L2-PANEL-05", sentence == RECORD_TRACKS_LITERAL and len(labels) == 1
              and len(pick(nodes, "dialog", "Audio and subtitles")) == 1
              and tracks == {"message": RECORD_TRACKS_LITERAL, "live": True},
              "M2-06 (3.3): with a recording live, the Tracks panel is on the bus once and its line, the refusal "
              "sentence, is one label node (the composer, the literal and the bus agree)",
              "composed %r, labels %d, read back %r" % (sentence, len(labels), tracks))
    nodes, rb = guide("rvtracks")
    if nodes:
        back = late(rb)
        tracks = back.get("tracks") or {}
        found = [n for n in nodes for v in (n.get("name"), n.get("description"), n.get("text"))
                 if v and RECORD_TRACKS_LITERAL in v]
        check("L2-PANEL-06", not found and tracks.get("live") is False,
              "M2-06 (3.3): with no recording the Tracks panel says nothing of one",
              "nodes %r, read back %r" % ([(n["role"], n.get("name")) for n in found], tracks))


# ------------------------------------- D-A11Y-13, D-A11Y-16, F-HARNESS-143

# The scenarios in which the guide does not show its group column: behind
# Sources and every form, the first-run form, and the wall. In every other
# guide scenario the column is shown, and the three-channel ones fit it
# whole.
COLUMN_HIDDEN_SCENARIOS = (
    "xtream", "addtyped", "editstored", "sourcesrow", "labelrow", "removelabel", "labelremove",
    "srvtyped", "srvpasted", "editlabel", "probing", "probefail", "rbcolon", "rbpass", "rbfeffrow",
    "rbnbsp", "rbdotted", "rbdottedfail", "rvpaste", "rvpaste2", "rvparen", "rvfrsrc", "rvpct",
    "rvpctrow", "rvcore", "rvdslash", "rvpctedit", "firstrun", "wall", "wallhelp")
COLUMN_SHOWN_SCENARIOS = ("query", "querynomatch", "banner", "rbfeffguide", "rvhelp", "rvtracks", "rvdetail")


def late(rb):
    return (rb or {}).get("LATE") or {}


def cached(name):
    """A guide scenario's (nodes, readbacks), walked once: from the cache
    when an earlier check walked it, so its size is graded once."""
    return _CACHE.get(("host2.qml", name)) or guide(name)


def column_on_bus(nodes, rb):
    """The group column's nodes: the list the guide's copy table names, and
    every entry and heading the shipping composer names over the guide's own
    scope list (both read from the scenario's readback, never typed here),
    as (role, name, showing, selected)."""
    groups_name = rb.get("groupsName")
    entries = set(rb.get("columnEntries") or [])
    out = []
    for n in nodes or []:
        role, name = n["role"], n.get("name") or ""
        if (role == "list" and name == groups_name) or (role in ("list item", "heading") and name in entries):
            states = n.get("state_names") or []
            out.append((role, name, "showing" in states, "selected" in states))
    return out


# ---- D-LOGO-28 (the lead's call J715, 2026-12-24): the logo consent dialog.
#
# The dialog's accessible name IS its message (Guide.qml: `Accessible.name:
# root.confirmMessage` on the ConfirmDialog), and since D-LOGO-28 that
# message is first a sentence that says the hosts are being counted and then
# the count the helper gave. Two scenes, both through the shipping
# toggleLogos over the host's fake service (host_guide.qml): `logosask`, the
# dialog as it opens, and `logoscount`, the dialog once the helper's own
# reply has been read by the shipping Model.logoConsentFromReply. What this
# does NOT observe: what a screen reader SAYS when the name changes under an
# open dialog -- the probe walks the tree and observes no events (the same
# limit as the text-change half of D-A11Y-1) -- and the production
# PanelWindow, the real Service.qml and a real screen reader.
LOGO_DIR = "/probe/cache/sources/k9"
LOGO_COUNTING = "Counting the hosts that logos would contact\u2026\nNothing is contacted to count them."
LOGO_COUNTED = ("Turning logos on will contact 2 hosts, the busiest being cdn.test (2 channels).\n"
                "3 of 4 channels carry a logo. Each one is fetched once and cached.\n"
                "No credentials are ever sent with a logo request.")


def logo_reply():
    """The helper's reply the host hands its fake service, read from the
    host's own line so the composer below is asked about the same bytes."""
    text = open(os.path.join(HERE, "host_guide.qml"), encoding="utf-8").read()
    hits = [line for line in text.splitlines() if line.startswith("  readonly property string logoReply: '")]
    if len(hits) != 1 or not hits[0].endswith("'"):
        return None
    return hits[0][len("  readonly property string logoReply: '"):-1]


def check_consent():
    reply = logo_reply()
    for cid, name, want, literal, expr in (
            ("L2-CONSENT-01", "logosask", {"kind": "logos", "open": True, "state": "pending", "ready": False, "asks": 1, "setterCalls": 0},
             LOGO_COUNTING, "M.logoConsentMessage(M.logoConsentPending(%s), %s)" % (json.dumps(LOGO_DIR), json.dumps(LOGO_DIR))),
            ("L2-CONSENT-04", "logoscount", {"kind": "logos", "open": True, "state": "ready", "ready": True, "asks": 1, "setterCalls": 0},
             LOGO_COUNTED, "M.logoConsentMessage(M.logoConsentFromReply(%s, %s, 0), %s)"
             % (json.dumps(reply or ""), json.dumps(LOGO_DIR), json.dumps(LOGO_DIR)))):
        nodes, rb = guide(name)
        if not nodes:
            continue
        n = int(cid[-2:])
        composed = model_try(expr)
        dialogs = with_role(nodes, "dialog")
        check(cid, composed == literal and len(dialogs) == 2 and len(pick(nodes, "dialog", literal)) == 1,
              "D-LOGO-28: the logo consent dialog %s (the composer, the literal and the bus agree, and it is the "
              "one dialog on the bus beside the guide's own)" % ("says it is counting as it opens, before any count" if name == "logosask"
                                          else "is named by the count the helper gave, the shipping reading of its reply"),
              "composed %r, dialogs %r" % (shown(composed or ""), [shown(d["name"]) for d in dialogs]))
        got = ((rb or {}).get("LATE") or {}).get("logos") or {}
        check("L2-CONSENT-%02d" % (n + 1), got == want,
              "D-LOGO-28: %s -- the guide asked its service once, the service's consent is `%s`, and the setter "
              "was not called" % (name, want["state"]),
              "read back %r, wanted %r" % (got, want))
        leaked = cred_leaks(nodes)
        check("L2-CONSENT-%02d" % (n + 2), not leaked,
              "D-LOGO-28: nothing in the %s tree carries a piece of a saved source's credential" % name,
              "; ".join(leaked))


def check_window():
    # F-HARNESS-143: the probe's guide window is SHOWN -- the frame that holds
    # the guide's tree carries `showing` -- so Qt polishes it and lays its item
    # views out the way a screen does. A copy whose window is hidden again
    # grades delegates no screen holds.
    unshown = []
    graded = 0
    staged = [("%s-%s" % (name, st), nodes) for name, (per, _rb) in _STAGED.items() for st, nodes in per.items()]
    for name, nodes in [(n, v[0]) for (h, n), v in sorted(_CACHE.items()) if h == "host2.qml"] + staged:
        frames = [i for i, n in enumerate(nodes or []) if n["role"] == "frame"
                  and i + 1 < len(nodes) and nodes[i + 1]["depth"] > n["depth"]]
        graded += 1
        if len(frames) != 1 or "showing" not in (nodes[frames[0]].get("state_names") or []):
            unshown.append((name, [nodes[i].get("state_names") for i in frames]))
    check("L2-WINDOW", graded >= 40 and not unshown,
          "F-HARNESS-143: in every guide scenario the guide's window is shown (its frame carries `showing`), so its "
          "item views are laid out as a screen lays them out",
          "%d scenarios graded; not shown: %r" % (graded, unshown))


def check_column():
    # D-A11Y-13: the column -- its list, its entries and the GROUPS heading --
    # is on the bus only while it is shown.
    hidden = {}
    graded = []
    for (host, name), (nodes, rb) in sorted(_CACHE.items()):
        if host != "host2.qml" or name not in COLUMN_HIDDEN_SCENARIOS:
            continue
        graded.append(name)
        found = column_on_bus(nodes, late(rb))
        if found:
            hidden[name] = [(r, shown(n)) for r, n, _s, _x in found]
    query_entries = late(cached("query")[1]).get("columnEntries") or []
    check("L2-COLUMN-HIDDEN", query_entries and len(graded) >= 20 and not hidden,
          "D-A11Y-13: the group column (the Groups list, its entries and the GROUPS heading) is off the bus while it "
          "is hidden -- behind Sources and every form, with no channels and on the wall",
          "%d scenarios graded; the plain guide's entries %r; on the bus: %r"
          % (len(graded), [shown(e) for e in query_entries], hidden))
    # And where it is shown and fits, it is whole: the list once, every entry
    # the guide composes once, and the selected one the scope's.
    wrong = {}
    for name in COLUMN_SHOWN_SCENARIOS:
        nodes, rb = cached(name)
        lrb = late(rb)
        entries = lrb.get("columnEntries") or []
        found = column_on_bus(nodes, lrb)
        names = sorted(n for _r, n, _s, _x in found)
        want = sorted([lrb.get("groupsName")] + entries)
        selected = [n for r, n, _s, sel in found if sel]
        if not entries or names != want or selected != [lrb.get("selectedEntry")]:
            wrong[name] = {"bus": [shown(n) for n in names], "guide": [shown(n) for n in want],
                           "selected": [shown(n) for n in selected], "scope": shown(lrb.get("selectedEntry"))}
    check("L2-COLUMN-SHOWN", not wrong,
          "D-A11Y-13: where the column is shown and fits, the bus offers the list and every entry the guide composes, "
          "each once, and the selected entry is the scope's",
          "differs: %r" % wrong)


RESHOW_HIDDEN = (("sources", "L2-RESHOW-02", {"sources_open": True}, "with Sources open"),
                 ("form", "L2-RESHOW-07", {"form_open": True}, "with the add form open (over Sources, whose list it hides)"),
                 ("wall", "L2-RESHOW-12", {}, "on the wall"),
                 ("wallscope", "L2-RESHOW-17", {}, "on the wall, the scope moved"))
RESHOW_BACK = (("back1", 3, "back from Sources", True), ("back2", 8, "back from the form", True),
               ("back3", 13, "back from the wall", True), ("back4", 18, "back from the wall, the scope moved there", False))


def reshow_view(nodes, rb):
    """What the bus shows of the column and the channel view: the column
    entries and the channel nodes under a channel list that carry `showing`,
    as name -> count, and the selected entries and the focused rows.
    `showing` is not "drawn": Qt's offscreen test is against the window, not
    the view's clip, so a delegate the view made for its cache buffer since
    its last layout reads showing too (D-A11Y-18; measured on 6ab3c63 in the
    shown probe's deep stage: rows 28 to 42 showing, 13 of them in view by
    the list's geometry, 28 to 40, and rows 43 and 44 on the bus not
    showing)."""
    up = parents(nodes or [])
    prefix = rb.get("channelsPrefix") or ""
    entries = set(rb.get("columnEntries") or [])
    col, rows, selected, focused = {}, {}, [], []
    for i, n in enumerate(nodes or []):
        states = n.get("state_names") or []
        name = n.get("name") or ""
        if n["role"] == "list item" and name in entries and "showing" in states:
            col[name] = col.get(name, 0) + 1
            if "selected" in states:
                selected.append(name)
        p = nodes[up[i]] if up[i] >= 0 else {}
        if (n["role"] == "list item" and CHANNEL_ROW_RE.search(name) and "showing" in states
                and p.get("role") == "list" and (p.get("name") or "").startswith(prefix)):
            rows[name] = rows.get(name, 0) + 1
            if "focused" in states:
                focused.append(name)
    return {"col": col, "rows": rows, "selected": selected, "focused": focused}


def reshow_in_view(rb):
    """What the views hold in view by their own geometry (host_guide.qml's
    inView, Qt's culling rule): the column entries by the shipping composer,
    and the channel rows by Model.rowAccessibleName."""
    v = rb.get("views") or {}
    count = rb.get("rowCount", 0)
    rows = v.get("rowShown") or []
    names = model_try("[%s].join('\\n')" % ",".join(
        "M.rowAccessibleName(%s)" % json.dumps({"name": nm, "rowIndex": i, "rowCount": count})
        for i, nm in rows)) if rows else ""
    return list(v.get("columnShown") or []), [x for x in (names or "").split("\n") if x]


def check_reshow():
    # D-A11Y-13 and D-A11Y-16: the re-show path. The column and the list are
    # longer than their viewports and neither sits where a position derived
    # from its top would put it; the guide leaves and returns four ways. A
    # view that came back with new delegates must come back where it was.
    per, rbs = guide_staged("reshow", RESHOW_STAGES)
    deep_nodes = per.get("deep")
    deep_rb = rbs.get("deep") or {}
    deep_col, deep_rows = reshow_in_view(deep_rb)

    def cursor_row(rb):
        v = rb.get("views") or {}
        return model_try("M.rowAccessibleName(%s)" % json.dumps(
            {"name": v.get("cursorName", ""), "rowIndex": v.get("cursorIndex", -1), "rowCount": rb.get("rowCount", 0)}))

    def whole(got, col, rows):
        missing = [n for n in col if got["col"].get(n) != 1] + [n for n in rows if got["rows"].get(n) != 1]
        return bool(col) and bool(rows) and not missing, missing

    deep = reshow_view(deep_nodes, deep_rb)
    want_row = cursor_row(deep_rb)
    ok, missing = whole(deep, deep_col, deep_rows)
    v = deep_rb.get("views") or {}
    check("L2-RESHOW-01", deep_nodes is not None and ok and deep["selected"] == [deep_rb.get("selectedEntry")]
          and deep["focused"] == [want_row] and want_row
          and len(deep_col) < (v.get("columnCount") or 0) and len(deep_rows) < (deep_rb.get("rowCount") or 0),
          "re-show: on a deep group with the cursor deep, the scope's entry is on the bus selected and showing, the "
          "cursor row focused and showing, every entry and row in view is on the bus once, and both the column and "
          "the list are longer than their viewports",
          "selected %r (scope %r), focused %r (cursor row %r); not on the bus once: %r; column %d of %d in view, "
          "list %d of %d in view"
          % ([shown(x) for x in deep["selected"]], shown(deep_rb.get("selectedEntry")), deep["focused"], want_row,
             [shown(x) for x in missing], len(deep_col), v.get("columnCount") or 0, len(deep_rows),
             deep_rb.get("rowCount") or 0))
    for stage, cid, flags, what in RESHOW_HIDDEN:
        nodes, rb = per.get(stage), rbs.get(stage) or {}
        found = hidden_on_bus(nodes or [], "Provider", rb=rb, column_hidden=True, **flags)
        check(cid, nodes is not None and not found,
              "re-show: %s, nothing the guide does not show is on the bus -- no column node, no channel row or tile "
              "off its shown list" % what,
              "hidden nodes on the bus: %r" % [(r, shown(n)) for r, n in found[:40]])
    for stage, first, what, same_place in RESHOW_BACK:
        nodes, rb = per.get(stage), rbs.get(stage) or {}
        got = reshow_view(nodes, rb)
        col, rows = reshow_in_view(rb)
        row = cursor_row(rb)
        check("L2-RESHOW-%02d" % first, nodes is not None and rb.get("selectedEntry")
              and got["selected"] == [rb.get("selectedEntry")]
              and (not same_place or rb.get("selectedEntry") == deep_rb.get("selectedEntry")),
              "re-show, %s: the scope's entry is on the bus, selected and showing, once" % what,
              "selected %r, scope %r" % ([shown(x) for x in got["selected"]], shown(rb.get("selectedEntry"))))
        check("L2-RESHOW-%02d" % (first + 1), nodes is not None and row and got["focused"] == [row]
              and (not same_place or row == want_row),
              "re-show, %s: the cursor row is on the bus, focused and showing, once" % what,
              "focused %r, the cursor row %r (before %r)" % (got["focused"], row, want_row))
        # The "whole" checks (L2-RESHOW-05, -10, -15, -20) can go red for
        # D-A11Y-18 as well as for a lost place: a delegate a contentY write
        # scrolls in or out keeps the culled state of the view's last full
        # layout, so an entry in view by geometry can be off the bus (m7's
        # L2-RESHOW-20: the GROUPS heading) until the next one.
        ok, missing = whole(got, col, rows)
        check("L2-RESHOW-%02d" % (first + 2), nodes is not None and ok,
              "re-show, %s: the column and the list are whole as their viewports show them -- every entry and row in "
              "view is on the bus, showing, once" % what,
              "in view but not on the bus once: %r; in view %r / %r" % ([shown(x) for x in missing],
                                                                       [shown(x) for x in col], rows))
        if same_place:
            check("L2-RESHOW-%02d" % (first + 3), nodes is not None and col == deep_col and rows == deep_rows,
                  "re-show, %s: the column holds in view the entries and the list the rows it held before" % what,
                  "entries %r -> %r; rows %r -> %r" % ([shown(x) for x in deep_col], [shown(x) for x in col],
                                                        deep_rows, rows))


# F-HARNESS-144 (2026-12-11): the second staged scenario, `srcshow`. Thirty
# saved sources, the cursor on the 25th; an add form opened over Sources and
# cancelled twice, the second time after a source was added behind it.
# F-HARNESS-107: and a sixth stage, the cursor on the Add source row.
SRCSHOW_STAGES = ("deep", "formkept", "backkept", "formgrown", "backgrown", "addrow")


def srcshow_rows(nodes, rb):
    """The Sources rows the bus offers: every list item under the Sources
    list, and those of them that are focused and showing, by name."""
    src = rb.get("sources") or {}
    up = parents(nodes or [])
    rows, focused = [], []
    for i, n in enumerate(nodes or []):
        p = nodes[up[i]] if up[i] >= 0 else {}
        if n["role"] == "list item" and p.get("role") == "list" and p.get("name") == src.get("listName"):
            rows.append(n.get("name") or "")
            states = n.get("state_names") or []
            if "focused" in states and "showing" in states:
                focused.append(n.get("name") or "")
    return rows, focused


def check_srcshow():
    # Guide.qml's viewVisibility: a hidden Sources list holds no row and comes
    # back where it stood, and when the sources changed behind the form its
    # reveal alone brings the cursor's row into view (m6s, that reveal made a
    # no-op, was green on every check before this one).
    per, rbs = guide_staged("srcshow", SRCSHOW_STAGES)

    def at(stage):
        rb = rbs.get(stage) or {}
        return per.get(stage), rb, rb.get("sources") or {}

    def cursor_name(src):
        names, cur = src.get("rowNames") or [], src.get("cursor", -1)
        return names[cur] if 0 <= cur < len(names) else None

    deep_nodes, deep_rb, deep = at("deep")
    deep_shown = deep.get("shown") or []
    rows, focused = srcshow_rows(deep_nodes, deep_rb)
    want = cursor_name(deep)
    check("L2-SRCSHOW-01", deep_nodes is not None and deep.get("found") and deep_rb.get("mode") == "sources"
          and deep.get("populated") is True and 0 < len(deep_shown) < deep.get("rowCount", 0)
          and deep.get("cursor", -1) >= len(deep_shown) and deep.get("cursor") in deep_shown[:-1]
          and deep.get("cursorWhole") is True and want and focused == [want],
          "Sources re-show: with more sources than a page and the cursor below the first page, the list is longer "
          "than its viewport, the cursor's row lies whole in view above the last row in view, and the bus offers it "
          "once, focused and showing",
          "found %r, mode %r, populated %r, rows in view %r of %r, cursor %r (whole %r), focused on the bus %r, "
          "the cursor's row %r" % (deep.get("found"), deep_rb.get("mode"), deep.get("populated"), deep_shown,
                                   deep.get("rowCount"), deep.get("cursor"), deep.get("cursorWhole"),
                                   [shown(x) for x in focused], shown(want)))
    for cid, stage, what in (("L2-SRCSHOW-02", "formkept", "with the add form open over Sources"),
                             ("L2-SRCSHOW-04", "formgrown", "with the add form open again and a source added behind it")):
        nodes, rb, src = at(stage)
        rows, _ = srcshow_rows(nodes, rb)
        names = set(src.get("rowNames") or [])
        stray = [n["name"] for n in (nodes or []) if n["role"] == "list item" and (n.get("name") or "") in names]
        grown = stage == "formgrown"
        check(cid, nodes is not None and src.get("found") and rb.get("mode") == "sourceEdit"
              and src.get("populated") is False and not src.get("shown") and not rows and not stray
              and src.get("cursor") == deep.get("cursor")
              and src.get("rowCount") == deep.get("rowCount", 0) + (1 if grown else 0)
              and src.get("marked") is (not grown),
              "Sources re-show, %s: the hidden list holds no row, the bus offers no Sources row, the cursor is "
              "where it was, and the list's mark is %s" % (what, "dropped: the sources changed" if grown else "kept"),
              "found %r, mode %r, populated %r, in view %r, rows on the bus %r, cursor %r (was %r), rows %r (were "
              "%r), marked %r" % (src.get("found"), rb.get("mode"), src.get("populated"), src.get("shown"),
                                  [shown(x) for x in (rows + stray)[:8]], src.get("cursor"), deep.get("cursor"),
                                  src.get("rowCount"), deep.get("rowCount"), src.get("marked")))
    nodes, rb, src = at("backkept")
    rows, focused = srcshow_rows(nodes, rb)
    check("L2-SRCSHOW-03", nodes is not None and rb.get("mode") == "sources" and src.get("populated") is True
          and bool(deep_shown) and src.get("shown") == deep_shown and src.get("cursorWhole") is True
          and want and focused == [want],
          "Sources re-show, the form cancelled with nothing changed: the list holds in view the rows it held "
          "before, and the cursor's row is on the bus once, focused and showing",
          "mode %r, populated %r, rows in view %r -> %r, cursor whole %r, focused on the bus %r"
          % (rb.get("mode"), src.get("populated"), deep_shown, src.get("shown"), src.get("cursorWhole"),
             [shown(x) for x in focused]))
    nodes, rb, src = at("backgrown")
    rows, focused = srcshow_rows(nodes, rb)
    back_want = cursor_name(src)
    check("L2-SRCSHOW-05", nodes is not None and rb.get("mode") == "sources" and src.get("populated") is True
          and src.get("rowCount") == deep.get("rowCount", 0) + 1 and src.get("cursor") == deep.get("cursor")
          and src.get("cursor") in (src.get("shown") or []) and src.get("cursorWhole") is True,
          "Sources re-show, the form cancelled after a source was added behind it: the cursor's row lies whole "
          "in view by the list's geometry (Guide.qml viewVisibility's reveal, the only positioner on this path)",
          "mode %r, populated %r, rows %r (were %r), cursor %r (was %r), rows in view %r, cursor whole %r"
          % (rb.get("mode"), src.get("populated"), src.get("rowCount"), deep.get("rowCount"), src.get("cursor"),
             deep.get("cursor"), src.get("shown"), src.get("cursorWhole")))
    def row_buttons(nodes, src):
        words = tuple(w + " " for w in (src.get("buttonWords") or []) if w)
        return [n.get("name") or "" for n in (nodes or [])
                if n["role"] == "push button" and words and (n.get("name") or "").startswith(words)]

    # F-HARNESS-107: a Sources row's Edit and Remove buttons are on the bus
    # only while their row shows them: for the cursor's row when it is a
    # source, and for no row when the cursor is on an action row.
    deep_buttons = row_buttons(deep_nodes, deep)
    add_nodes, add_rb, add = at("addrow")
    _, add_focused = srcshow_rows(add_nodes, add_rb)
    add_buttons = row_buttons(add_nodes, add)
    check("L2-SRCSHOW-07", deep_nodes is not None and add_nodes is not None and len(deep_buttons) == 2
          and add.get("cursorKind") == "add" and add.get("cursorWhole") is True
          and add_focused == [cursor_name(add)] and not add_buttons,
          "Sources re-show: the cursor's source row offers its Edit and Remove buttons, and with the cursor on the "
          "Add source row the bus offers no row button at all",
          "buttons on a source row %r; on the add row: cursor kind %r, whole %r, focused %r, buttons %r"
          % ([shown(x) for x in deep_buttons], add.get("cursorKind"), add.get("cursorWhole"),
             [shown(x) for x in add_focused], [shown(x) for x in add_buttons]))
    check("L2-SRCSHOW-06", nodes is not None and back_want and back_want == want and focused == [back_want],
          "Sources re-show, the form cancelled after a source was added behind it: the cursor's row is on the bus "
          "once, focused and showing",
          "focused on the bus %r, the cursor's row %r (before %r)"
          % ([shown(x) for x in focused], shown(back_want), shown(want)))


# ---------------------------------------------------------------- main

# The node dump (D-A11Y-13, 2026-12-03): with A11Y_NODES_JSON set, every
# guide and bar scenario's node list -- each stage of a staged one under
# "<scenario>-<stage>" -- for a node-list-by-node-list comparison of two
# trees, which is how a floor or a ceiling is re-levelled. Off by default.
# It is a SINK (CLAUDE.md rule 5; parallel rule 7): it holds what the bus
# held, so it is written 0600 into a directory only its owner can enter, and
# a run asked to write it anywhere else refuses before it starts anything.
# ---------------------------------------------------------------- D-SRC-78

# Lane C of keep18100 (2026-12-13): sources a validator refuses, kept for
# repair. The scenes (host_guide.qml, `repairScenes`) build the fake
# service's state from the SHARED fixture tests/fixtures/state-repair.json
# through the shipping Model.parseState and Model.sourceViews. What this
# reads of the fixture is read from the file too, never typed here.
REPAIR_STAGES = ("edit", "revealed")
# Pieces of case 3's stored addresses and labels (a full-width at-sign
# credential address, its derived label and a typed label holding the
# credential): none may be on the bus in any Name, Value or Description.
REPAIR_PIECES = ("cdn.test", "get.php", "get2.php", "\uff20", "qqqqqq", "zzzzzz")
# Case 5's kept guide address, an IPv4 literal followed by a dot.
EPG_REPAIR_PIECES = ("239.255", "g.xml")
REPAIR_ROW_SPOKEN = "needs repair, press Enter to fix the address or x to remove it"


def repair_case(prefix):
    fx = json.load(open(os.path.join(REPO, "tests", "fixtures", "state-repair.json"), encoding="utf-8"))
    for c in fx["cases"]:
        if c["name"].startswith(prefix):
            return c["stored"]
    return None


def pieces_on_bus(nodes, pieces):
    found = []
    for n in nodes or []:
        for field in ("name", "description", "text"):
            value = n.get(field) or ""
            for piece in pieces:
                if piece in value:
                    found.append("%s %r carries %r on its %s" % (n["role"], shown(n.get("name") or "(unnamed)"),
                                                                 shown(piece), field))
    return found


def repair_rb(rb, tag="LATE"):
    return ((rb or {}).get(tag) or {}).get("repair") or {}


def check_repair():
    case3 = repair_case("3:") or {"sources": [{"url": ""}, {"url": ""}]}
    first_url = case3["sources"][0]["url"]
    stars = "*" * len(first_url)

    # P1 repairrow: the Sources list over two records kept for repair.
    nodes, rb = guide("repairrow")
    if nodes:
        r = repair_rb(rb)
        names = r.get("sourceNames") or []
        heard = [n["name"] for n in with_role(nodes, "list item")]
        check("L2-REPAIR-01", len(names) == 2 and all(heard.count(nm) == 1 for nm in names)
              and names[0].startswith("Saved source, " + REPAIR_ROW_SPOKEN)
              and names[1].startswith("Saved source 2, " + REPAIR_ROW_SPOKEN),
              "D-SRC-78: each source kept for repair is one Sources row on the bus, named by "
              "Model.sourceAccessibleName with its fixed label (`Saved source`, `Saved source 2`) and "
              "the repair words",
              "composed %r; list items on the bus %r" % ([shown(n) for n in names], [shown(h) for h in heard]))
        check_row_buttons("L2-REPAIR-02", nodes, "Saved source")
        found = pieces_on_bus(nodes, REPAIR_PIECES) + cred_leaks(nodes)
        check("L2-REPAIR-03", not found,
              "D-SRC-78 (S9): no Name, Value or Description in the Sources list carries a piece of a stored "
              "address or of a stored label, the typed label that is a credential included",
              "; ".join(found))
        check("L2-REPAIR-04", r.get("cursorRepair") is True and r.get("footerEnterFix") is True
              and r.get("footerTextFix") is True,
              "D-SRC-78 (S15): with the cursor on a row kept for repair, the footer offers `Enter fix`",
              "cursor repair %r, the pairs carry Enter fix %r, the drawn hints carry it %r"
              % (r.get("cursorRepair"), r.get("footerEnterFix"), r.get("footerTextFix")))

    # P2 repairedit: Enter on that row opens its edit form; then Ctrl+R.
    per, rbs = guide_staged("repairedit", REPAIR_STAGES)
    edit = per.get("edit") or []
    revealed = per.get("revealed") or []
    re_ = repair_rb(rbs, "edit")
    rr = repair_rb(rbs, "revealed")
    if edit:
        check("L2-REPAIR-05", re_.get("formActive") is True and re_.get("formRepair") is True
              and re_.get("formSource") == case3["sources"][0]["key"],
              "D-SRC-78 (S15): Enter on a row kept for repair opens its edit form (never a switch)",
              "form active %r, repair %r, source %r" % (re_.get("formActive"), re_.get("formRepair"), re_.get("formSource")))
        check_field("L2-REPAIR-06", edit, "Playlist URL or path", stars,
                    "D-SRC-78 (S13): the held playlist field is heard as stars, one per character of the "
                    "stored address, with no Description")
        check_field("L2-REPAIR-07", edit, "Label, optional", "",
                    "D-SRC-78 (S9): the form's label field is empty: a stored label is never handed over")
        d = (re_.get("drawn") or {}).get("playlist") or {}
        check("L2-REPAIR-08", d.get("found") is True and d.get("stars") is True and d.get("raw") is False
              and (re_.get("held") or {}).get("playlist") is True,
              "D-SRC-78 (S13): the held playlist field DRAWS stars while it is not revealed (its TextInput's text)",
              "drawn %r, held %r" % (d, re_.get("held")))
        msg = re_.get("errorMessage") or ""
        lines = [n for n in edit if (n.get("name") or "") == msg]
        check("L2-REPAIR-09", msg != "" and msg == re_.get("validatorMessage") and re_.get("errorField") == "playlist"
              and len(lines) >= 1,
              "D-SRC-78 (S13): the form opens on the validator's own sentence for the stored address, on the "
              "playlist field, and the sentence is on the bus",
              "result line %r (field %r), the validator says %r; nodes carrying it: %r"
              % (shown(msg), re_.get("errorField"), shown(re_.get("validatorMessage")),
                 [n["role"] for n in lines]))
        found = pieces_on_bus(edit, REPAIR_PIECES) + cred_leaks(edit)
        check("L2-REPAIR-10", not found,
              "D-SRC-78: nothing in the edit form's tree carries a piece of the stored address or label",
              "; ".join(found))
    if revealed:
        check_field("L2-REPAIR-11", revealed, "Playlist URL or path", stars,
                    "D-SRC-78 (S13): revealed, the held playlist field is STILL heard as stars, with no "
                    "Description (the reveal is for the eyes)")
        d = (rr.get("drawn") or {}).get("playlist") or {}
        check("L2-REPAIR-12", rr.get("revealed") is True and d.get("raw") is True and d.get("stars") is False,
              "D-SRC-78 (S13): Ctrl+R draws the stored address in the field, for the user to read and fix",
              "revealed %r, drawn %r" % (rr.get("revealed"), d))
        found = pieces_on_bus(revealed, REPAIR_PIECES) + cred_leaks(revealed)
        check("L2-REPAIR-13", not found and rr.get("playlistIntact") is True and re_.get("playlistIntact") is True
              and rr.get("labelEmpty") is True,
              "D-SRC-78: revealed, nothing on the bus carries a piece of it, and the field still holds the stored "
              "address, character for character (before and after the reveal)",
              "intact %r then %r, label empty %r; %s"
              % (re_.get("playlistIntact"), rr.get("playlistIntact"), rr.get("labelEmpty"), "; ".join(found)))

    # P3 repairremove: the remove dialog on that row.
    nodes, rb = guide("repairremove")
    if nodes:
        composed = model_says('M.confirmRemoveMessage("Saved source", false, true)')
        literal = "Remove \u201cSaved source\u201d? Its saved address is deleted."
        check("L2-REPAIR-14", composed == literal and repair_rb(rb).get("confirmMessage") == literal
              and len(pick(nodes, "dialog", literal)) == 1,
              "D-SRC-78: the remove dialog on a row kept for repair is the repair sentence (the composer, the "
              "literal, the guide and the bus agree)",
              "composed %r, the guide %r, dialogs %r"
              % (shown(composed), shown(repair_rb(rb).get("confirmMessage")),
                 [shown(n["name"]) for n in with_role(nodes, "dialog")]))
        found = pieces_on_bus(nodes, REPAIR_PIECES) + cred_leaks(nodes)
        check("L2-REPAIR-15", not found,
              "D-SRC-78: nothing in the remove dialog's tree carries a piece of the stored address or label",
              "; ".join(found))

    # P4 repairhead: the stored active source is kept for repair.
    nodes, rb = guide("repairhead")
    if nodes:
        spoken = model_says("M.REPAIR_HEAD_SPOKEN")
        # D-SRC-87 (2026-12-18; the lead's call J121): the head's words say
        # that typing here fixes the saved source, which it now does.
        literal = ("Your saved source needs repair, paste or type its corrected address, or fix or remove it "
                   "in Saved sources")
        dialogs = [n["name"] for n in with_role(nodes, "dialog")]
        check("L2-REPAIR-16", spoken == literal and dialogs.count(literal) == 1 and "Set up a playlist" not in dialogs,
              "D-SRC-78 (F23), D-SRC-87: the first-run form the guide opens on, when the stored active source is "
              "kept for repair, is named by the repair head, not `Set up a playlist`",
              "composed %r; dialogs on the bus %r" % (shown(spoken), [shown(d) for d in dialogs]))
        r = repair_rb(rb)
        check("L2-REPAIR-17", r.get("emptyTitle") == model_says("M.REPAIR_HEAD_TITLE")
              and r.get("emptyProse") == model_says("M.REPAIR_FORM_PROSE")
              and len(pick(nodes, "push button", "Saved sources, 1")) == 1
              and model_says("M.REPAIR_FIX_BUTTON") == "Fix" and len(pick(nodes, "push button", "Fix")) == 1
              and not pick(nodes, "push button", "Load"),
              "D-SRC-78, D-SRC-87 (J125): the head and prose the form draws are the repair strings, the "
              "saved-sources link counts the row kept for repair, and the submit button reads `Fix`, not `Load`",
              "title %r, prose %r, buttons %r" % (shown(r.get("emptyTitle")), shown(r.get("emptyProse")),
                                                   [shown(n["name"]) for n in with_role(nodes, "push button")]))
        found = pieces_on_bus(nodes, ("239.255.0.2", "x.m3u")) + cred_leaks(nodes)
        check("L2-REPAIR-18", not found,
              "D-SRC-78: nothing on the first-run form carries a piece of the stored active address",
              "; ".join(found))

    # D-SRC-87 (2026-12-18; the lead's calls J121 to J127): the repair head
    # fixes the saved source in place, by its URL form and by its Xtream
    # form, and the pinned Sources row counts the rows that need repair.
    head_pieces = ("239.255.0.2", "x.m3u")
    nodes, rb = guide("repairheadxtream")
    if nodes:
        title = model_says("M.REPAIR_XTREAM_TITLE")
        literal = "Fix with Xtream login"
        r = repair_rb(rb)
        named = [n for n in nodes if (n.get("name") or "") == "Add Xtream login"]
        check("L2-REPAIR-24", title == literal and len(pick(nodes, "dialog", literal)) == 1
              and len(pick(nodes, "heading", literal)) == 1 and not named
              and len(pick(nodes, "push button", "Fix")) == 1 and r.get("formRepairs") is True,
              "D-SRC-87 (J123, J125): the head's Xtream link opens the form that fixes the saved source: its "
              "dialog and heading read `Fix with Xtream login`, nothing reads `Add Xtream login`, and its submit "
              "button reads `Fix`",
              "composed %r; dialogs %r, headings %r, buttons %r, `Add Xtream login` on %r, the guide repairs %r"
              % (shown(title), [shown(n["name"]) for n in with_role(nodes, "dialog")],
                 [shown(n["name"]) for n in with_role(nodes, "heading")],
                 [shown(n["name"]) for n in with_role(nodes, "push button")],
                 [n["role"] for n in named], r.get("formRepairs")))
        found = pieces_on_bus(nodes, head_pieces) + cred_leaks(nodes)
        check("L2-REPAIR-25", not found,
              "D-SRC-87: nothing on the head's Xtream form carries a piece of the stored active address",
              "; ".join(found))
    nodes, rb = guide("repairheadsubmit")
    if nodes:
        r = repair_rb(rb)
        spoken = model_says("M.REPAIR_HEAD_SPOKEN")
        found = pieces_on_bus(nodes, head_pieces) + cred_leaks(nodes)
        check("L2-REPAIR-26", r.get("lastSourceCall") == "repair" and r.get("formProbing") is True
              and r.get("formRepairs") is True and len(pick(nodes, "dialog", spoken)) == 1 and not found,
              "D-SRC-87 (J121): Enter on the repair head with an address typed asks the service to REPAIR the "
              "saved source (repairActiveSource), never to add one beside it, and the form keeps the repair "
              "head's name while it fetches",
              "the guide called %r, fetching %r, repairs %r, dialogs %r; %s"
              % (r.get("lastSourceCall"), r.get("formProbing"), r.get("formRepairs"),
                 [shown(n["name"]) for n in with_role(nodes, "dialog")], "; ".join(found)))
    nodes, rb = guide("repairbeside")
    if nodes:
        r = repair_rb(rb)
        composed = model_says("M.sourcesRowAccessibleName(2, 1)")
        literal = "Sources, 2 saved, 1 needs repair"
        check("L2-REPAIR-27", composed == literal and r.get("repairRowCount") == 1
              and len(pick(nodes, "push button", literal)) == 1 and not pick(nodes, "push button", "Sources, 2 saved"),
              "D-SRC-87 (J127): with a usable source active beside a record kept for repair, the pinned Sources "
              "row under the group list counts the row that needs repair",
              "composed %r, the guide counts %r; buttons %r"
              % (shown(composed), r.get("repairRowCount"), [shown(n["name"]) for n in with_role(nodes, "push button")]))
        found = pieces_on_bus(nodes, head_pieces) + cred_leaks(nodes)
        check("L2-REPAIR-28", not found,
              "D-SRC-87: nothing on the guide carries a piece of the address kept for repair",
              "; ".join(found))

    # P5 epgrepairbanner: the active source's saved guide address is kept.
    nodes, rb = guide("epgrepairbanner")
    if nodes:
        banner = model_says("M.EPG_REPAIR_BANNER")
        literal = "Saved EPG address needs repair \u00b7 channels still work \u00b7 edit the source in Sources"
        lt = late(rb)
        alerts = [n["name"] for n in with_role(nodes, "alert message")]
        check("L2-REPAIR-19", banner == literal and lt.get("bannerKind") == "epgRepair" and alerts == [literal],
              "D-SRC-79: with the active source's saved guide address kept for repair, the banner is announced "
              "once, in its own words",
              "kind %r, composed %r, alert names %r" % (lt.get("bannerKind"), shown(banner), [shown(a) for a in alerts]))
        found = pieces_on_bus(nodes, EPG_REPAIR_PIECES) + leaks(nodes)
        check("L2-REPAIR-20", not found,
              "D-SRC-79: nothing on the guide carries a piece of the kept guide address",
              "; ".join(str(f) for f in found))

    # P2, a second record: case 7's first address holds a NUL after a
    # well-formed host. An address field that is not held reads such an
    # address as its scheme and host, so this is the scene where the held
    # field's stars are the only thing between the bus and the host.
    case7 = repair_case("7:") or {"sources": [{"url": ""}]}
    nodes, rb = guide("repairnul")
    if nodes:
        r = repair_rb(rb)
        check_field("L2-REPAIR-22", nodes, "Playlist URL or path", "*" * len(case7["sources"][0]["url"]),
                    "D-SRC-78 (S13): a held playlist field whose stored address has a well-formed host is heard "
                    "as stars, not as its scheme and host")
        found = pieces_on_bus(nodes, ("cdn.test", "a.m3u", "b.m3u"))
        check("L2-REPAIR-23", r.get("formRepair") is True and not found,
              "D-SRC-78 (S13): nothing on that form carries a piece of the stored address, its host included",
              "form repair %r; %s" % (r.get("formRepair"), "; ".join(found)))

    # P6 repairdone (D-SRC-80): the probe of a repair succeeds.
    nodes, rb = guide("repairdone")
    if nodes:
        sub = repair_rb(rb, "SUBMITTED")
        r = repair_rb(rb)
        fields = [n for n in with_role(nodes, "text") if n.get("name") in ("Playlist URL or path", "Label, optional",
                                                                             "EPG URL, optional")]
        check("L2-REPAIR-21", sub.get("formProbing") is True and sub.get("pendingProbeId") == case3["sources"][0]["key"]
              and r.get("formActive") is False and r.get("inSources") is True and not fields,
              "D-SRC-80: when the probe of a repaired address succeeds -- the replacement's key as `id`, the "
              "edited record as `replacedId` -- the form closes onto Sources and its fields leave the bus "
              "(red: the form stays on its fetching line)",
              "submitted: probing %r, pending %r; after: form %r, in Sources %r, field nodes %r"
              % (sub.get("formProbing"), sub.get("pendingProbeId"), r.get("formActive"), r.get("inSources"),
                 [shown(n["name"]) for n in fields]))


NODE_KEYS = ("depth", "role", "name", "description", "text", "state_names")


def private_dir_problem(path):
    d = os.path.dirname(os.path.abspath(path))
    try:
        st = os.stat(d)
    except OSError as exc:
        return "%s cannot be read (%s)" % (d, exc.strerror)
    if st.st_uid != os.getuid() or st.st_mode & 0o077:
        return "%s is %o, owned by uid %d: others can enter it" % (d, st.st_mode & 0o777, st.st_uid)
    return ""


def write_private(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)


def node_dump():
    out = {}
    for (_host, sname), (snodes, _rb) in _CACHE.items():
        out[sname] = [{k: n.get(k) for k in NODE_KEYS} for n in (snodes or [])]
    for sname, (per, _rb) in _STAGED.items():
        for st, snodes in per.items():
            out["%s-%s" % (sname, st)] = [{k: n.get(k) for k in NODE_KEYS} for n in (snodes or [])]
    return out


nodes_json = os.environ.get("A11Y_NODES_JSON")


def main():
    if nodes_json and private_dir_problem(nodes_json):
        print("REFUSING to run: the node dump would be written where others can read it: %s"
              % private_dir_problem(nodes_json))
        return 2
    # KEEP_TREE=1 means "a mutation is already applied to the throwaway tree,
    # do not rebuild it". It has to gate BOTH builders or a bar mutation is
    # silently undone before it is graded.
    if os.environ.get("KEEP_TREE") != "1":
        subprocess.check_call([sys.executable, os.path.join(HERE, "make_tree.py")],
                              stdout=subprocess.DEVNULL)
        subprocess.check_call([sys.executable, os.path.join(HERE, "make_hosts.py")],
                              stdout=subprocess.DEVNULL)
    # Lane 1's fidelity guard gates this run. Lane 2's guide scenarios grade
    # the same generated copy, so every claim below rests on that copy still
    # being the shipping guide. A guard that cannot run is recorded as a
    # FAILURE, never skipped: a green run over a drifted copy looks like
    # proof, which is the whole failure this harness exists to end.
    sys.path.insert(0, os.path.join(REPO, "tests", "a11y"))
    try:
        import fidelity
        drift = fidelity.guard_tree(TREE)
        check("L2-FIDELITY", not drift,
              "the generated copy the guide scenarios grade is still the shipping Guide.qml",
              "; ".join(str(d) for d in drift))
        # The bar half needs no projection: its copy is byte-identical, and
        # make_hosts.py refuses to build a tree where it is not.
        check("L2-FID-BAR", not fidelity.ungraded_surfaces(REPO, {"Guide.qml", "BarWidget.qml"}),
              "every tracked QML that declares accessibility is graded by a scenario",
              "%r" % (fidelity.ungraded_surfaces(REPO, {"Guide.qml", "BarWidget.qml"}),))
    except Exception as exc:      # noqa: BLE001 - reporting it IS the handling
        check("L2-FIDELITY", False,
              "lane 1's fidelity guard could not run, so nothing below is trustworthy",
              "%s: %s" % (type(exc).__name__, exc))

    only = set(sys.argv[1:])
    for name, fn in (("bar", check_bar), ("firstrun", check_firstrun),
                     ("banner", check_banner), ("query", check_query),
                     ("scale", check_scale), ("xtream", check_xtream),
                     ("sources", check_sources), ("reshow", check_reshow),
                     ("srcshow", check_srcshow),
                     ("repair", check_repair),
                     ("consent", check_consent),
                     ("record", check_record),
                     ("column", check_column), ("window", check_window)):
        if only and name not in only:
            continue
        fn()

    out_json = os.environ.get("LANE2_JSON")
    if out_json:
        open(out_json, "w").write(json.dumps(RESULTS, indent=1))
    if nodes_json:
        write_private(nodes_json, json.dumps(node_dump(), indent=0))

    return grade(RESULTS, BASELINE)


def grade(results, baseline):
    """Print the run's verdict and return its exit status."""
    failures = [r for r in results if not r["ok"]]
    # The first figure counts RECORDS, as every recorded run of this file
    # does; a check a scenario grades twice is two of them (F-HARNESS-146).
    print("%d checks, %d failures" % (len(results), len(failures)))
    print("%d distinct ids" % len(set(r["id"] for r in results)))
    for r in failures:
        print("  FAIL %-16s %s" % (r["id"], r["label"]))
        if r["detail"]:
            print("       %s" % r["detail"])

    # The baseline is a SET, and the run is graded against it here rather than
    # by a human comparing counts with a document.
    #
    # That comparison is what failed. 0.7.8 added one unguarded
    # `root.service.recheckBuild()` to Guide.open(); the fake service here has
    # no such method, so open() threw and every statement below it never ran.
    # The run went from 3 failures to 31, every guide scenario fell below its
    # own node-count floor, and it stayed that way through a release --
    # because nobody ran this, and because "compare against the baseline in
    # docs/QA-A11Y.md" is a step a person performs and therefore a step a
    # person skips. A machine does it now.
    # F-HARNESS-146: an id that names two checks makes that set ambiguous, so
    # the run is refused whatever its failures read, on a green run too.
    collisions = id_collisions(results)
    if collisions:
        print("\nID COLLISION: an id names more than one check, so the baseline, "
              "a set of ids, cannot say which of them failed.")
        for cid, labels in collisions:
            print("  %s" % cid)
            for label in labels:
                print("       %s" % label)
        return 1
    ids = sorted(set(r["id"] for r in failures))
    if ids == sorted(baseline):
        print("\nbaseline: exactly the %d recorded failures, and nothing else."
              % len(baseline))
        return 0
    unexpected = [i for i in ids if i not in baseline]
    fixed = [i for i in baseline if i not in ids]
    print("\nOFF BASELINE.")
    if unexpected:
        print("  NEW failures, not in the recorded baseline: %s" % ", ".join(unexpected))
    if fixed:
        print("  recorded failures that now PASS: %s" % ", ".join(fixed))
        print("  if that is the fix, update BASELINE here and the table in docs/QA-A11Y.md")
    return 1


# The failures shipping code is known to produce, by id. Every one is a filed
# defect, not harness noise. A run that matches this set exactly is GREEN,
# because that is what "no regression" means for a harness whose baseline is
# deliberately red.
# L2-XT-05 / L2-XT-06 (D-A11Y-1, the Xtream server and username publishing
# provider credentials as their accessible Value) left the set on 2026-10-31,
# when the drawn field went off the bus and a masked sibling took its place.
# L2-XT-11 (the eye buttons publishing checked=true on a form where no field
# can be masked) left it on 2026-11-11, round 4c (D-A11Y-12's siblings): an
# eye button is on the bus only while it is shown, and it is shown only on a
# field that can be masked, so the Xtream form puts none there. Measured in a
# nested headless cage: the xtream scenario held four `Hide query` buttons,
# all checked, on 93d034b and holds none on this tree, and L2-XT-11 passes.
# The set is empty; D-A11Y-10's four failures (L2-Q-04-LIT, L2-Q-06,
# L2-SC-03-LIT, L2-SC-06) were never in it and read off it until round 4d
# (2026-11-12), when the hidden wall's tiles left the bus (D-A11Y-12, F7):
# each was a list row and the wall's tile for the same channel, re-parented
# to the guide dialog while the wall was hidden, so "exactly one" saw two.
# Measured in a nested headless cage: query held two `BBC One HD, row 1 of 1`
# items on c00be80 and holds one now, and scale10k's `Channel 0, row 1 of
# 10,000` likewise; all four pass and the run is on baseline.
BASELINE = []


if __name__ == "__main__":
    sys.exit(main())
