"""D-SINK-156 (2026-12-23, the lead's calls J418 to J438 under the owner's
standing authority of 2026-11-09): the corpora the deleting sinks are held
to, built from the pieces in tests/fixtures/free-text-fold.json's
`deleting` block, so that tests/test_shown_text.py, tests/test_state.py and
tests/Model.test.js build the same texts from one definition. Each corpus's
count and sha256 (its texts joined by LF, as UTF-16LE) are pinned in the
block, and each suite checks them before it reads a text.

Positions are code points, as Python indexes a str: node builds them over
Array.from, so a text holding an astral character is cut at the same place.
Every credential is fake (qqqqqq, zzzzzz, aaaaaa, bbbbbb, hosts under .test).
"""
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "fixtures", "free-text-fold.json"), encoding="ascii") as fh:
    BLOCK = json.load(fh)["deleting"]

# The label oracle's runs (J423): the fake credentials of the label rows.
LABEL_RUNS = re.compile("q{2,}|z{2,}|a{3,}|b{3,}")
# The display oracle's runs.
RUNS = re.compile("q{2,}|z{2,}")


def _fill(layout, entity, control, nxt):
    return layout.replace("{E}", entity).replace("{c}", control).replace("{n}", nxt)


def entity():
    """A numeric entity of a delimiter or a look-alike (`ents30`), a control
    right after it, and a character that may continue its digits, in four
    layouts: at, colon, slash and scheme (15,600)."""
    return [_fill(lay, e, c, n) for _, lay in BLOCK["layouts"] for e in BLOCK["ents30"]
            for c in BLOCK["ctls13"] for n in BLOCK["next10"]]


def census():
    """The entity corpus's layouts with a control at every place strictly
    inside the entity's spelling and none after it (75,920)."""
    out = []
    for _, lay in BLOCK["layouts"]:
        for e in BLOCK["ents30"]:
            for n in BLOCK["next10"]:
                for c in BLOCK["ctls13"]:
                    for pos in range(1, len(e)):
                        out.append(_fill(lay, e[:pos] + c + e[pos:], "", n))
    return out


def standin():
    """Each of 20 slash spellings as every slash of a URL whose path holds
    the credential, one of six controls at every place of the URL (6,204)."""
    out = []
    for s in BLOCK["slashes20"]:
        base = "http:" + s + s + "cdn.test" + s + "live" + s + "qqqqqq" + s + "zzzzzz" + s + "1.ts"
        for c in BLOCK["ctls6"]:
            for at in range(len(base) + 1):
                out.append("News " + base[:at] + c + base[at:] + " HD")
    return out


def _inserts(text, lo, hi, controls):
    out = []
    for pos in range(max(lo, 0), min(hi, len(text)) + 1):
        for c in controls:
            out.append(text[:pos] + c + text[pos:])
    return out


def join6():
    """A delimiter spelled one way at a time (`@`, `:`, the slashes and the
    double slashes, each with its escapes and look-alikes), one of six
    controls at every place of the spelling, its edges and one past it."""
    t = BLOCK["join6"]
    six = t["controls"]
    out = []
    for host in t["hosts"]:
        for at in t["at"]:
            head = "News qqqqqq:zzzzzz"
            out += _inserts(head + at + host + " HD", len(head) - 1, len(head) + len(at) + 1, six)
        for colon in t["colon"]:
            head = "News qqqqqq"
            out += _inserts(head + colon + "zzzzzz@" + host + " HD", len(head) - 1, len(head) + len(colon) + 1, six)
    for sl in t["slash"]:
        for scheme_colon in t["schemeColons"]:
            head = "News http" + scheme_colon
            text = head + sl + sl + "cdn.test" + sl + "live" + sl + "qqqqqq" + sl + "zzzzzz" + sl + "1.ts HD"
            out += _inserts(text, len(head) - 1, len(head) + 2 * len(sl) + 1, six)
    for dbl in t["double"]:
        head = "News http:"
        out += _inserts(head + dbl + "qqqqqq:zzzzzz@cdn.test/x HD", len(head) - 1, len(head) + len(dbl) + 1, six)
    return out


def standin6():
    """Every slash spelling of join6, the double slashes too, in a URL whose
    path holds the credential, one of six controls at every place of it."""
    t = BLOCK["join6"]
    out = []
    for sl in t["slash"] + t["double"]:
        text = "News http:" + sl + sl + "cdn.test" + sl + "live" + sl + "qqqqqq" + sl + "zzzzzz" + sl + "1.ts HD"
        out += _inserts(text, len("News "), len(text) - len(" HD"), t["controls"])
    return out


def realistic():
    """Names, groups and guide texts a provider writes, each as written and
    with each of five stray controls at every place; no credential in any
    (3,304)."""
    r = BLOCK["realistic"]
    out = []
    for n in r["names"]:
        out.append(n)
        for c in r["controls"]:
            for at in range(len(n) + 1):
                out.append(n[:at] + c + n[at:])
    return out


def line_seps():
    """The entity corpus's layouts with U+2028 or U+2029 after the first six
    entities, before four characters (192): the label paste deletes both
    with the controls (the node suite)."""
    ls = BLOCK["lineSeps"]
    return [_fill(lay, e, c, n) for _, lay in BLOCK["layouts"] for e in BLOCK["ents30"][:ls["ents"]]
            for c in ls["seps"] for n in ls["next"]]


def _controls65():
    return [chr(c) for lo, hi in BLOCK["hostSweep"]["controlRanges"] for c in range(lo, hi + 1)]


def host_sweep():
    """Each scheme and host of `hostSweep` as `News <url> HD`, with each of
    the 65 controls in the scheme (after its first letter), inside the mark
    (after its colon) and right after it (7,020): D-SINK-160 (J433), where a
    control right after the `//` printed the host the guide withholds."""
    h = BLOCK["hostSweep"]
    out = []
    for s in h["schemes"]:
        for host in h["hosts"]:
            for c in _controls65():
                out.append("News " + s[:1] + c + s[1:] + "://" + host + " HD")
                out.append("News " + s + ":" + c + "//" + host + " HD")
                out.append("News " + s + "://" + c + host + " HD")
    return out


def trailing():
    """Each URL of `hostSweep`, without its `/x` and then with it, and a
    control that ends the text (4,680): D-SINK-161 (J434), where a control
    ending a host was cut before the union read the text."""
    h = BLOCK["hostSweep"]
    out = []
    for keep in (False, True):
        for s in h["schemes"]:
            for host in h["hosts"]:
                for c in _controls65():
                    out.append("News " + s + "://" + (host if keep else host[:-2]) + c)
    return out


BUILDERS = {"entity": entity, "census": census, "standin": standin, "join6": join6, "standin6": standin6,
            "realistic": realistic, "lineSeps": line_seps, "host": host_sweep, "trailing": trailing}


def digest(texts):
    return hashlib.sha256("\n".join(texts).encode("utf-16-le", "surrogatepass")).hexdigest()


def corpus(name):
    """The corpus `name`, with its pinned count and sha256 (count, sha256)
    beside what was built."""
    texts = BUILDERS[name]()
    pin = BLOCK["corpora"][name]
    return texts, (pin["count"], pin["sha256"]), (len(texts), digest(texts))


def runs(text, pattern=RUNS):
    return set(pattern.findall(text))


def beyond(have, allowed):
    """The runs of `have` no run of `allowed` contains."""
    return {r for r in have if not any(r in a for a in allowed)}
