"""D-EPG-19 and D-EPG-20 (2026-12-19, the validator round; the lead's calls
J205 and J206 under the owner's standing authority of 2026-11-09): the epg
verb's cached window is asked about the address the fetch would read, never
about the text it was handed.

Until then `cmd_epg` asked `needs_refetch(window, url, ...)` first, whose
key was the sha256 of the text stripped by Python's whole whitespace set,
and only a refetch reached the validator. So a text the fetch refuses (a
U+2028 or U+3000 tail, a byte-order mark before one) was answered from the
cached window of the address it stripped to, and a local path with such an
edge from another file's window. And `source_key` encoded the text as
strict UTF-8, so a guide file whose name is not UTF-8 (a lone surrogate, as
surrogateescape reads its byte) ended `internal` at every fetch (D-EPG-20).
Now `fetch_address`, the fetch's whole judgment before any contact, runs
first, and the window is keyed on the validated target, encoded
surrogatepass.

Every case runs the shipping verb in process (`helper.main`), as
tests/test_fetch_url_edges.py does, against a server bound to the literal
127.0.0.1 that counts its GETs; every row asserts the request count, never a
log line. The resolver is replaced: the literal 127.0.0.1 passes with
AI_NUMERICHOST, which looks nothing up, and any other name is recorded and
refused, and the record is asserted empty. Built from code points, so this
file stays ASCII (CLAUDE.md 8).
"""
import contextlib
import hashlib
import http.server
import io
import json
import os
import shutil
import socket
import tempfile
import threading
import unittest
from unittest import mock

from helper_loader import load_helper

helper = load_helper()

NOW = 1781870400
GUIDE = ('<?xml version="1.0" encoding="UTF-8"?><tv><channel id="a.test"><display-name>A</display-name></channel>'
         '<programme start="20260619120000 +0000" stop="20260619130000 +0000" channel="a.test"><title>T</title>'
         '</programme></tv>\n').encode("ascii")
# Python's str.strip() set: the 29 code points str.isspace() reads.
STRIP = [c for c in range(0x110000) if chr(c).isspace()]
BOM = chr(0xFEFF)


def old_key(text):
    """e62b0843's source_key, written out as its old format: the sha256 of
    the text stripped by Python's whitespace set, strict UTF-8."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:16]


class EpgWindowKeyTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="omarchy-iptv-epgkey-")
        self.addCleanup(shutil.rmtree, self.root, True)
        self.cache = os.path.join(self.root, "cache")
        self.gets = []
        gets = self.gets

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                gets.append(self.path)
                self.send_response(200)
                self.send_header("Content-Type", "application/xml")
                self.send_header("Content-Length", str(len(GUIDE)))
                self.end_headers()
                self.wfile.write(GUIDE)

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.address = "http://127.0.0.1:%d/guide.xml" % self.httpd.server_address[1]
        self.asked = []
        real = socket.getaddrinfo
        asked = self.asked

        def guarded(host, port, family=0, type=0, proto=0, flags=0):
            if host == "127.0.0.1":
                return real(host, port, family, type, proto, flags | socket.AI_NUMERICHOST)
            asked.append(host)
            raise socket.gaierror(socket.EAI_NONAME, "the test looks nothing up")

        patch = mock.patch.object(socket, "getaddrinfo", guarded)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(lambda: self.assertEqual(self.asked, []))

    def epg(self, text, origin="user"):
        """-> (exit code, reply, GETs this run made)."""
        env = {helper.URL_ENV: text, helper.ORIGIN_ENV: origin}
        before = len(self.gets)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            with mock.patch.dict(os.environ, env):
                code = helper.main(["epg", "--cache-dir", self.cache, "--now", str(NOW)])
        lines = out.getvalue().strip("\n").split("\n")
        return code, (json.loads(lines[-1]) if lines[-1] else None), len(self.gets) - before

    def seed(self, text=None):
        """Fetch a window: the address over the server, +1, or a local
        file, +0."""
        code, reply, gets = self.epg(text or self.address)
        self.assertEqual((code, reply["ok"], reply["fromCache"], gets), (0, True, False, 0 if text else 1))

    def rekey(self, key):
        """Rewrite the cached window's key, as an older release would have
        written it."""
        path = os.path.join(self.cache, helper.EPG_WINDOW_FILE)
        with open(path, encoding="utf-8") as fh:
            head, _, body = fh.read().partition("\n")
        meta = json.loads(head)
        meta["sourceKey"] = key
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(meta) + "\n" + body)

    def expected(self, text):
        """What the fetch makes of `text`, by the shipping readers: the
        refusal's reply code, or the validated target."""
        value = helper.url_edges_once(text)
        checked = helper.validate_source_url(value)
        if not checked["ok"]:
            return "refused", helper._RESOLVE_CODES.get(checked["code"], checked["code"])
        return "target", checked["url"]

    def test_e1_the_seed_is_fetched_once_and_then_answered_from_the_window(self):
        self.seed()
        code, reply, gets = self.epg(self.address)
        self.assertEqual((code, reply["fromCache"], gets), (0, True, 0))

    def test_e2_a_text_the_fetch_refuses_is_refused_and_one_it_reads_as_the_seed_is_answered(self):
        self.seed()
        texts = []
        for c in STRIP + [0xFEFF]:
            texts += [chr(c) + self.address, self.address + chr(c)]
        texts += [BOM + BOM + self.address] + [BOM + chr(c) + self.address for c in STRIP]
        got, want = [], []
        for text in texts:
            code, reply, gets = self.epg(text)
            kind, value = self.expected(text)
            label = ascii(text[:2] + "..." + text[-2:])
            if kind == "refused":
                want.append((label, False, value, "", 0))
                got.append((label, reply["ok"], (reply.get("error") or {}).get("code"), reply.get("sourceHost"), gets))
            elif value == self.address:
                want.append((label, True, True, 0))
                got.append((label, reply["ok"], reply.get("fromCache"), gets))
            else:
                # Another target: fetched, and the window keyed on it, so
                # the seed's window is put back for the next text.
                want.append((label, True, False, 1))
                got.append((label, reply["ok"], reply.get("fromCache"), gets))
                self.seed()
        self.assertEqual(got, want)
        # The rows are not vacuous: most texts are refused, and the ones the
        # validator reads as the seed are answered from its window.
        self.assertEqual((len(texts), sum(1 for w in want if w[1] is False) >= 40,
                          sum(1 for w in want if w[1:] == (True, True, 0)) >= 8), (2 * len(STRIP) + 2 + 1 + len(STRIP), True, True))

    def test_e3_a_local_path_with_an_edge_is_never_answered_from_another_files_window(self):
        guide = os.path.join(self.root, "guide.xml")
        with open(guide, "wb") as fh:
            fh.write(GUIDE)
        self.seed(guide)
        wrong = []
        for c in STRIP:
            text = guide + chr(c)
            code, reply, gets = self.epg(text)
            kind, value = self.expected(text)
            if reply["ok"] and reply["fromCache"] and not (kind == "target" and value == guide):
                wrong.append(hex(c))
        self.assertEqual(wrong, [])

    def test_e4_a_window_an_older_release_keyed_is_still_answered(self):
        guide = os.path.join(self.root, "guide.xml")
        with open(guide, "wb") as fh:
            fh.write(GUIDE)
        got = []
        for text in (self.address, guide):
            shutil.rmtree(self.cache, True)
            code, reply, gets = self.epg(text)
            got.append((code, reply["fromCache"], gets))
            self.rekey(old_key(text))
            code, reply, gets = self.epg(text)
            got.append((code, reply["fromCache"], gets))
        self.assertEqual(got, [(0, False, 1), (0, True, 0), (0, False, 0), (0, True, 0)])

    def test_e5_a_window_keyed_on_a_text_now_refused_does_not_answer(self):
        self.seed()
        refused = "http://cdn" + chr(0x2764) + ".test/g.xml"
        self.rekey(old_key(refused))
        code, reply, gets = self.epg(refused)
        self.assertEqual((reply["ok"], reply.get("fromCache"), (reply.get("error") or {}).get("code"), reply["sourceHost"], gets),
                         (False, None, "bad_url", "", 0))

    def test_e6_a_guide_file_whose_name_is_not_utf8_is_fetched_and_then_cached(self):
        name = os.path.join(self.root, "g" + chr(0xDCFF) + ".xml")
        with open(os.fsencode(name), "wb") as fh:
            fh.write(GUIDE)
        self.assertTrue(helper.validate_source_url(name)["ok"])
        first = self.epg(name)
        second = self.epg(name)
        self.assertEqual([(code, reply["ok"], reply.get("fromCache"), (reply.get("error") or {}).get("code"))
                          for code, reply, _gets in (first, second)],
                         [(0, True, False, None), (0, True, True, None)])

    def test_e7_a_scheme_in_capitals_reads_the_seeds_window(self):
        self.seed()
        code, reply, gets = self.epg("HTTP" + self.address[4:])
        self.assertEqual((code, reply["fromCache"], gets), (0, True, 0))

    def test_e8_a_list_the_playlist_chose_is_refused_whatever_its_window(self):
        self.seed()
        listed = self.address + "," + self.address.replace("guide", "other")
        self.rekey(old_key(listed))
        code, reply, gets = self.epg(listed, origin="playlist")
        self.assertEqual((reply["ok"], reply.get("fromCache"), (reply.get("error") or {}).get("code"), reply["sourceHost"], gets),
                         (False, None, "bad_url", "", 0))


    # J229 (7) (2026-12-19; the lead's call under the owner's standing
    # authority of 2026-11-09, the review's tests findings): E7 seeds the
    # window with the canonical address, so a window keyed on the text it
    # was handed (mutant P7, `source_key(url)` in fetch_window) still
    # matched it; and E6 asked one file, so an encoding that folds two
    # names into one (mutant P14, `replace` for `surrogatepass`) passed.
    def test_e9_a_non_canonical_text_fetched_with_no_window_is_answered_from_its_own_window(self):
        got = []
        for text in ("HTTP" + self.address[4:], self.address + "#f"):
            shutil.rmtree(self.cache, True)
            for _ in range(2):
                code, reply, gets = self.epg(text)
                got.append((code, reply["ok"], reply.get("fromCache"), gets))
        self.assertEqual(got, [(0, True, False, 1), (0, True, True, 0)] * 2)

    def test_e10_two_guide_files_whose_names_differ_in_a_byte_that_is_not_utf8_keep_their_own_windows(self):
        names = [os.path.join(self.root, "g" + chr(code) + ".xml") for code in (0xDCFE, 0xDCFF)]
        for name in names:
            with open(os.fsencode(name), "wb") as fh:
                fh.write(GUIDE)
        # One window per cache folder: the second name is fetched, not
        # answered from the first's window, and is then its own window.
        got = []
        for name in names + names[1:]:
            code, reply, gets = self.epg(name)
            got.append((code, reply["ok"], reply.get("fromCache"), (reply.get("error") or {}).get("code")))
        self.assertEqual(got, [(0, True, False, None)] * 2 + [(0, True, True, None)])


if __name__ == "__main__":
    unittest.main()
