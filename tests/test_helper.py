"""CLI-level tests for bin/omarchy-iptv (subprocess, temp cache dir).

Network tests talk to throw-away servers on 127.0.0.1 only, never the
network.
"""
import argparse
import gzip
import http.server
import json
import os
import re
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from helper_loader import load_helper

ROOT = pathlib.Path(__file__).resolve().parent.parent
HELPER = ROOT / "bin" / "omarchy-iptv"
FIXTURES = ROOT / "tests" / "fixtures"
helper = load_helper()
SMALL_PLAYLIST = b"#EXTM3U\n#EXTINF:-1 tvg-id=\"local.test\",Local\nhttp://stream.example.test/x.m3u8\n"


class LocalHttp:
    """Loopback HTTP server for hardening tests. `seen[path]` holds the request
    headers of the last request for that path. Routes:
      /playlist   a small valid playlist
      /trickle    a 200 that drips playlist lines forever (S-05)
    Extra routes: {path: callable(handler)}."""

    def __init__(self, routes=None):
        seen = self.seen = {}
        table = self.routes = {"/playlist": self.serve_playlist, "/trickle": self.serve_trickle}
        if routes:
            table.update(routes)

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                seen[self.path] = dict(self.headers.items())
                route = table.get(self.path)
                if route is None:
                    self.send_response(404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                route(self)

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def url(self, path, userinfo=""):
        return "http://%s127.0.0.1:%d%s" % (userinfo + "@" if userinfo else "", self.port, path)

    @staticmethod
    def serve_playlist(handler):
        handler.send_response(200)
        handler.send_header("Content-Type", "audio/x-mpegurl")
        handler.send_header("Content-Length", str(len(SMALL_PLAYLIST)))
        handler.end_headers()
        handler.wfile.write(SMALL_PLAYLIST)

    @staticmethod
    def serve_trickle(handler):
        handler.send_response(200)
        handler.send_header("Content-Type", "audio/x-mpegurl")
        handler.send_header("Content-Length", str(10 ** 9))
        handler.end_headers()
        line = b"#EXTINF:-1,Drip\nhttp://stream.example.test/drip.m3u8\n"
        try:
            while True:
                handler.wfile.write(line)
                handler.wfile.flush()
                time.sleep(0.05)
        except OSError:
            return   # the client gave up: the deadline fired

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def run(*args, env=None):
    merged = dict(os.environ)
    if env:
        merged.update(env)
    completed = subprocess.run([sys.executable, str(HELPER), *args], capture_output=True, text=True, env=merged, timeout=30)
    payload = None
    if completed.stdout.strip():
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
    return completed.returncode, payload, completed.stderr


class PlaylistCommandTest(unittest.TestCase):
    def test_local_playlist_writes_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, status, _ = run("playlist", "--url", str(FIXTURES / "basic.m3u"), "--cache-dir", tmp)
            self.assertEqual(code, 0)
            self.assertTrue(status["ok"])
            self.assertEqual(status["kind"], "playlist")
            self.assertEqual(status["channelCount"], 3)
            self.assertEqual(status["groupCount"], 3)
            self.assertFalse(status["stale"])
            channels = json.loads((pathlib.Path(tmp) / "channels.json").read_text(encoding="utf-8"))
            self.assertEqual(channels["version"], 1)
            self.assertEqual(channels["count"], 3)
            self.assertEqual(channels["sourceHost"], "local file")
            self.assertEqual(channels["channels"][0]["id"], "t:bbc1.uk")
            written = json.loads((pathlib.Path(tmp) / "playlist-status.json").read_text(encoding="utf-8"))
            self.assertEqual(written["channelCount"], 3)
            mode = (pathlib.Path(tmp) / "channels.json").stat().st_mode & 0o777
            self.assertEqual(mode, 0o600)

    def test_missing_file_reports_error_and_keeps_stale_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            run("playlist", "--url", str(FIXTURES / "basic.m3u"), "--cache-dir", tmp)
            code, status, stderr = run("playlist", "--url", "/nonexistent/list.m3u", "--cache-dir", tmp)
            self.assertEqual(code, 1)
            self.assertFalse(status["ok"])
            self.assertEqual(status["error"]["code"], "not_found")
            self.assertTrue(status["stale"])
            self.assertIn("not found", stderr)
            self.assertTrue((pathlib.Path(tmp) / "channels.json").exists())

    def test_refuses_unsupported_scheme(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, status, _ = run("playlist", "--url", "ftp://h.test/x.m3u", "--cache-dir", tmp)
            self.assertEqual(code, 1)
            self.assertEqual(status["error"]["code"], "unsupported_scheme")
            self.assertFalse(status["stale"])

    def test_empty_playlist_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = pathlib.Path(tmp) / "empty.m3u"
            empty.write_text("#EXTM3U\n", encoding="utf-8")
            code, status, _ = run("playlist", "--url", str(empty), "--cache-dir", tmp)
            self.assertEqual(code, 1)
            self.assertEqual(status["error"]["code"], "empty_playlist")


class CliContractTest(unittest.TestCase):
    SUBCOMMANDS = ("playlist", "epg", "play", "stop", "status", "state", "cache", "config")

    def test_every_subcommand_is_implemented(self):
        # Exit 3 (not implemented) must never appear; failures are structured errors.
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "no.sock")
            cases = (
                (["epg", "--now-only", "--cache-dir", tmp], "no_cache"),
                (["play", "--id", "t:x", "--cache-dir", tmp, "--socket", missing], "no_cache"),
                (["play", "--url", "http://h.test/a.m3u8", "--socket", missing], "not_running"),
                (["stop", "--socket", missing], "not_running"),
                (["status", "--socket", missing], "not_running"),
            )
            for args, expected in cases:
                code, payload, _ = run(*args)
                self.assertEqual(code, 1, args)
                self.assertFalse(payload["ok"])
                self.assertEqual(payload["kind"], args[0])
                self.assertEqual(payload["error"]["code"], expected, args)
            code, payload, _ = run("state", "--state-dir", tmp, "show")
            self.assertEqual(code, 0)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["kind"], "state")
            code, payload, _ = run("cache", "--cache-dir", tmp, "remove", "--key", "not-a-key")
            self.assertEqual(code, 1)
            self.assertEqual(payload["kind"], "cache")
            self.assertEqual(payload["error"]["code"], "bad_key")
            # D-SINK-18. No path to give it, so the scratch config home is
            # named through the environment; it has no shell.json, which is a
            # structured refusal and not an exit 3.
            code, payload, _ = run("config", "shield", env={"XDG_CONFIG_HOME": os.path.join(tmp, "config")})
            self.assertEqual(code, 1)
            self.assertEqual(payload["kind"], "config")
            self.assertEqual(payload["error"]["code"], "config_absent")

    def test_usage_errors_exit_2_without_json(self):
        # A bare `playlist` is no longer a usage error: --url is optional
        # since D-SINK-8 (the shell passes the URL in $OMARCHY_IPTV_URL), and
        # neither given is a JSON `bad_url` status (tests/test_url_env.py).
        for args in (["play"], ["play", "--id", "a", "--url", "b"], ["state"], ["state", "favorite", "add"],
                     ["state", "source"], ["state", "source", "add"], ["cache"], ["cache", "remove"],
                     ["config"], ["config", "shield", "/etc/passwd"], ["bogus"]):
            code, payload, _ = run(*args)
            self.assertEqual(code, 2, args)
            self.assertIsNone(payload, args)

    def test_help_lists_every_subcommand(self):
        completed = subprocess.run([sys.executable, str(HELPER), "--help"], capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0)
        for name in self.SUBCOMMANDS:
            self.assertIn(name, completed.stdout)
        self.assertNotIn("TODO", completed.stdout)

    def test_xdg_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "XDG_CACHE_HOME": os.path.join(tmp, "cache"),
                "XDG_STATE_HOME": os.path.join(tmp, "state"),
                "XDG_RUNTIME_DIR": os.path.join(tmp, "run"),
            }
            code, status, _ = run("playlist", "--url", str(FIXTURES / "basic.m3u"), env=env)
            self.assertEqual(code, 0)
            cache = pathlib.Path(tmp) / "cache" / "omarchy-iptv"
            self.assertTrue((cache / "channels.json").is_file())
            self.assertEqual(cache.stat().st_mode & 0o777, 0o700)
            code, payload, _ = run("state", "favorite", "add", "t:bbc1.uk", env=env)
            self.assertEqual(code, 0)
            self.assertTrue((pathlib.Path(tmp) / "state" / "omarchy-iptv" / "state.json").is_file())
            code, payload, _ = run("status", env=env)
            self.assertEqual(code, 1)
            self.assertEqual(payload["error"]["code"], "not_running")
            self.assertFalse(payload["running"])

    def test_exactly_one_json_line_on_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            for args in (["playlist", "--url", str(FIXTURES / "basic.m3u"), "--cache-dir", tmp],
                         ["playlist", "--url", "/nonexistent.m3u", "--cache-dir", tmp],
                         ["status", "--socket", os.path.join(tmp, "none.sock")]):
                completed = subprocess.run([sys.executable, str(HELPER), *args], capture_output=True, text=True, timeout=30)
                self.assertEqual(len(completed.stdout.strip().splitlines()), 1, args)
                json.loads(completed.stdout)

    def test_stderr_and_stdout_never_contain_the_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            url = "https://user:secretpw@h.test/get.php?username=u&password=p&type=m3u_plus"
            completed = subprocess.run([sys.executable, str(HELPER), "playlist", "--url", url, "--cache-dir", tmp, "--timeout", "0.001"],
                                       capture_output=True, text=True, timeout=30)
            self.assertEqual(completed.returncode, 1)
            for secret in ("secretpw", "password=p", "get.php"):
                self.assertNotIn(secret, completed.stdout + completed.stderr)
            self.assertIn("h.test", completed.stdout)


class RedirectTest(unittest.TestCase):
    """S-06: a redirect to another origin drops the Basic credentials derived
    from a user:pw@ source URL; redirects to non-http(s) schemes are refused.
    Two loopback servers on different ports stand in for two hosts."""

    def setUp(self):
        self.other = LocalHttp()
        self.addCleanup(self.other.close)

        def redirect(to):
            def route(handler):
                handler.send_response(302)
                handler.send_header("Location", to)
                handler.send_header("Content-Length", "0")
                handler.end_headers()
            return route

        self.first = LocalHttp({
            "/cross": redirect(self.other.url("/playlist")),
            "/same": redirect("/playlist"),
            "/ftp": redirect("ftp://127.0.0.1:9/secret/list.m3u"),
            "/file": redirect("file:///etc/passwd"),
            "/data": redirect("data:text/plain,%23EXTM3U"),
            "/loop": redirect("/loop"),
        })
        self.addCleanup(self.first.close)

    def fetch(self, path):
        with tempfile.TemporaryDirectory() as tmp:
            return run("playlist", "--url", self.first.url(path, "user:pw"), "--cache-dir", tmp, "--timeout", "5")

    def test_cross_origin_redirect_drops_authorization(self):
        """D-SINK-57 (2026-10-29): a typed LOOPBACK source whose redirect names
        another port is redirected to another HOST, refused at connect
        (tests/test_destinations.py holds that). So the two servers stand in
        for two PUBLIC hosts here, through the one test seam that reads
        127.0.0.1 as global (helper_loader.loopback_reads_public), with the
        helper run in this process -- the seam reaches no subprocess."""
        import contextlib
        import io
        from helper_loader import loopback_reads_public
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, loopback_reads_public(helper), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = helper.main(["playlist", "--url", self.first.url("/cross", "user:pw"), "--cache-dir", tmp,
                                "--timeout", "5"])
        status, stderr = json.loads(out.getvalue().strip().splitlines()[-1]), err.getvalue()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(status["channelCount"], 1)
        self.assertEqual(self.first.seen["/cross"]["Authorization"], "Basic dXNlcjpwdw==")
        self.assertNotIn("Authorization", self.other.seen["/playlist"])
        self.assertNotIn("Cookie", self.other.seen["/playlist"])
        self.assertEqual(self.other.seen["/playlist"]["User-Agent"], helper.USER_AGENT)

    def test_same_origin_redirect_keeps_authorization(self):
        code, status, stderr = self.fetch("/same")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(status["channelCount"], 1)
        self.assertEqual(self.first.seen["/playlist"]["Authorization"], "Basic dXNlcjpwdw==")

    def test_redirects_to_other_schemes_are_refused(self):
        for path in ("/ftp", "/file", "/data"):
            code, status, stderr = self.fetch(path)
            self.assertEqual(code, 1, path)
            self.assertEqual(status["error"]["code"], "unsafe_redirect", path)
            self.assertEqual(status["sourceHost"], "127.0.0.1")
            for secret in ("user:pw", "passwd", "secret", "list.m3u", "EXTM3U", "127.0.0.1:9"):
                self.assertNotIn(secret, json.dumps(status) + stderr, path)
            if path == "/ftp":
                # ftp passes urllib's own check and is refused by our handler.
                self.assertEqual(status["error"]["message"], "playlist from 127.0.0.1 redirected to an unsupported scheme 'ftp'")
            else:
                # file:/data: are refused by urllib itself (3xx HTTPError).
                self.assertEqual(status["error"]["message"], "playlist redirect from 127.0.0.1 not followed")

    def test_redirect_loop_is_an_error_not_a_hang(self):
        started = time.monotonic()
        code, status, _ = self.fetch("/loop")
        self.assertLess(time.monotonic() - started, 5.0)
        self.assertEqual(code, 1)
        self.assertEqual(status["error"]["code"], "unsafe_redirect")

    def test_request_origin(self):
        self.assertEqual(helper.request_origin("HTTPS://User:pw@Host.Test:8443/x?y"), ("https", "host.test", 8443))
        self.assertEqual(helper.request_origin("http://h.test/x"), ("http", "h.test", None))
        self.assertNotEqual(helper.request_origin("https://h.test/"), helper.request_origin("http://h.test/"))


class HardeningTest(unittest.TestCase):
    """Size caps, unsafe paths, timeouts and status bookkeeping (docs/QA.md test inventory)."""

    def test_sparse_65mb_file_is_too_large_without_reading_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            huge = os.path.join(tmp, "huge.m3u")
            open(huge, "wb").close()
            os.truncate(huge, 65 * 1024 * 1024)
            started = time.monotonic()
            code, status, stderr = run("playlist", "--url", huge, "--cache-dir", tmp)
            self.assertLess(time.monotonic() - started, 2.0)
            self.assertEqual(code, 1)
            self.assertEqual(status["error"]["code"], "too_large")
            self.assertNotIn(tmp, json.dumps(status) + stderr)   # base name only (D-QA-12)
            self.assertIn("huge.m3u", status["error"]["message"])

    def test_unsafe_paths_are_refused_without_echoing_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = os.path.join(tmp, "link.m3u")
            os.symlink("/proc/self/environ", link)
            for source in ("/proc/self/environ", "/dev/zero", "/sys/kernel/vmcoreinfo", link):
                code, status, stderr = run("playlist", "--url", source, "--cache-dir", tmp)
                self.assertEqual(code, 1, source)
                self.assertEqual(status["error"]["code"], "unsafe_path", source)
                self.assertNotIn("/proc/self", json.dumps(status) + stderr)
            code, status, _ = run("playlist", "--url", "/nonexistent/dir/list.m3u", "--cache-dir", tmp)
            self.assertEqual(status["error"]["code"], "not_found")
            self.assertEqual(status["error"]["message"], "playlist file not found: list.m3u")

    def test_gzip_bomb_playlist_is_too_large(self):
        with tempfile.TemporaryDirectory() as tmp:
            bomb = os.path.join(tmp, "bomb.m3u.gz")
            with open(bomb, "wb") as handle:
                handle.write(gzip.compress(b"#EXTM3U\n" + b"\0" * (65 << 20), compresslevel=1))
            self.assertLess(os.path.getsize(bomb), 1 << 20)
            code, status, _ = run("playlist", "--url", bomb, "--cache-dir", tmp)
            self.assertEqual(code, 1)
            self.assertEqual(status["error"]["code"], "too_large")

    def test_timeout_is_honoured_against_a_silent_server(self):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)   # accepts the TCP handshake, never answers
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]
        with tempfile.TemporaryDirectory() as tmp:
            started = time.monotonic()
            code, status, _ = run("playlist", "--url", "http://127.0.0.1:%d/list.m3u" % port, "--cache-dir", tmp, "--timeout", "0.5")
            self.assertLess(time.monotonic() - started, 5.0)
            self.assertEqual(code, 1)
            self.assertEqual(status["error"]["code"], "network")
            self.assertEqual(status["sourceHost"], "127.0.0.1")
            self.assertTrue((pathlib.Path(tmp) / "playlist-status.json").is_file())

    def test_local_http_download_reads_the_whole_body_in_chunks(self):
        server = LocalHttp()
        self.addCleanup(server.close)
        with tempfile.TemporaryDirectory() as tmp:
            code, status, stderr = run("playlist", "--url", server.url("/playlist"), "--cache-dir", tmp, "--timeout", "5")
            self.assertEqual(code, 0, stderr)
            self.assertEqual(status["channelCount"], 1)
            self.assertEqual(status["sourceHost"], "127.0.0.1")
            self.assertEqual(server.seen["/playlist"]["User-Agent"], helper.USER_AGENT)
            self.assertNotIn("Authorization", server.seen["/playlist"])

    def test_trickling_server_trips_the_wall_clock_deadline(self):
        # S-05: --timeout is per socket operation; a server that keeps sending
        # a byte at a time must still be cut off by the wall-clock budget.
        server = LocalHttp()
        self.addCleanup(server.close)
        with tempfile.TemporaryDirectory() as tmp:
            started = time.monotonic()
            code, status, stderr = run("playlist", "--url", server.url("/trickle"), "--cache-dir", tmp, "--timeout", "5",
                                       env={helper.HTTP_DEADLINE_ENV: "1"})
            elapsed = time.monotonic() - started
            self.assertLess(elapsed, 4.0, "deadline did not fire (%.1f s)" % elapsed)
            self.assertEqual(code, 1)
            self.assertEqual(status["error"]["code"], "timeout")
            # D-LIVE-11: the message never states a duration (the guide shows
            # "Timed out", the README states the deadline).
            self.assertEqual(status["error"]["message"], "playlist download from 127.0.0.1 exceeded its deadline")
            self.assertNotRegex(status["error"]["message"], r"\d+ ?s\b")
            self.assertEqual(status["sourceHost"], "127.0.0.1")
            self.assertNotIn("/trickle", json.dumps(status) + stderr)
            self.assertIn("exceeded its deadline", stderr)

    def test_default_deadline_is_sixty_seconds_or_three_times_the_timeout(self):
        original = os.environ.pop(helper.HTTP_DEADLINE_ENV, None)
        try:
            self.assertEqual(helper.http_deadline(20), 60.0)
            self.assertEqual(helper.http_deadline(0.5), 60.0)
            self.assertEqual(helper.http_deadline(30), 90.0)
            os.environ[helper.HTTP_DEADLINE_ENV] = "junk"
            self.assertEqual(helper.http_deadline(20), 60.0)
            os.environ[helper.HTTP_DEADLINE_ENV] = "0.25"
            self.assertEqual(helper.http_deadline(20), 0.25)
        finally:
            os.environ.pop(helper.HTTP_DEADLINE_ENV, None)
            if original is not None:
                os.environ[helper.HTTP_DEADLINE_ENV] = original

    def test_status_file_written_on_failure_with_fetched_at_carried_over(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, first, _ = run("playlist", "--url", str(FIXTURES / "basic.m3u"), "--cache-dir", tmp)
            self.assertEqual(code, 0)
            code, status, _ = run("playlist", "--url", os.path.join(tmp, "missing.m3u"), "--cache-dir", tmp)
            self.assertEqual(code, 1)
            written = json.loads((pathlib.Path(tmp) / "playlist-status.json").read_text(encoding="utf-8"))
            self.assertEqual(written, status)
            self.assertFalse(written["ok"])
            self.assertTrue(written["stale"])
            self.assertEqual(written["fetchedAt"], first["fetchedAt"])
            self.assertEqual(written["sourceHost"], "local file")

class SharedRedactionVectors(unittest.TestCase):
    """The same fixture tests/Model.test.js runs.

    CLAUDE.md: a rule implemented in both JavaScript and Python gets ONE shared
    fixture that both implementations run. Before this existed the two were
    pinned by disjoint hand-written lists whose every vector carried exactly one
    '@', so D-SINK-1 was invisible to both suites at once.
    """

    def vectors(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "fixtures", "redaction-vectors.json"), encoding="utf-8") as fh:
            return json.load(fh)["vectors"]

    def test_every_shared_vector_keeps_its_host_and_loses_every_credential(self):
        bad = []
        for v in self.vectors():
            out = helper.redact_urls(v["text"])
            if v["host"] not in out:
                bad.append("%s -> host missing: %s" % (v["why"], out))
                continue
            for frag in v["mustNotAppear"]:
                if frag in out:
                    bad.append("%s -> leaked %r: %s" % (v["why"], frag, out))
        self.assertEqual([], bad)

    def test_d_epg_18_redacting_a_redacted_text_changes_nothing(self):
        """D-EPG-18 (2026-11-12): what redact_urls prints is read again by a
        redactor -- a programme description is stored redacted and redacted
        where it is shown, a helper line is redacted by the shell -- so its
        output must read as itself. The withheld token holds a space, which
        ends a run, and a second pass printed `http://[redacted] withheld]`
        for every vector whose host is withheld (12 of the 88 the fixture
        held that day). The node suite holds Model.redactUrls over each
        `py` output to the vector's `js` the same way."""
        vectors = self.vectors()
        self.assertGreaterEqual(sum(1 for v in vectors if helper.HOST_WITHHELD in helper.redact_urls(v["text"])), 12)
        bad = []
        for v in vectors:
            once = helper.redact_urls(v["text"])
            twice = helper.redact_urls(once)
            if twice != once:
                bad.append("%s -> %r then %r" % (v["why"], once, twice))
        self.assertEqual([], bad)

    def test_f_sink_15_the_display_reading_prints_the_rfc_host_on_every_bare_http_vector(self):
        """F-SINK-15 (2026-10-29): the DISPLAY side of the shared fixture, which
        only the node suite ran (sourceLabel, hostOf). The helper's display
        printer is source_host (urllib's RFC reading), and it must print each
        bare http(s) vector's `rfcHost` (or its `host` where the two readings
        agree) and none of `displayMustNotAppear`. The model's sourceLabel
        ended its userinfo at JS whitespace and printed the USERNAME for the
        two F-SINK-15 vectors; this side never did, and the test keeps the
        two mirrors on one reading. Mutation-checked: a source_host that cut
        the userinfo at whitespace goes red on both.

        D-SINK-133 (2026-12-18; the lead's calls J139 and J158 under the
        owner's standing authority of 2026-11-09): a vector the source
        validator refuses carries `refused: true`, and source_host reads no
        host from it, "" (four bare http vectors: D-SINK-35's two and
        F-SINK-15's two, which the node suite reads as `unknown source`)."""
        bare = [v for v in self.vectors() if re.match(r"^https?://", v["text"], re.I)]
        self.assertGreaterEqual(len(bare), 20)
        self.assertEqual(2, sum(1 for v in bare if re.match(r"^https?://[^/?#]*\s[^/?#]*@", v["text"])))
        self.assertEqual(4, sum(1 for v in bare if v.get("refused") is True))
        bad = []
        for v in bare:
            host = helper.source_host(v["text"])
            if (v.get("refused") is True) == helper.validate_source_url(v["text"], origin="cli")["ok"]:
                bad.append("%s -> refused is %r" % (v["why"], v.get("refused")))
            want = "" if v.get("refused") is True else v.get("rfcHost", v["host"]).lower()
            leaked = [f for f in v.get("displayMustNotAppear", v["mustNotAppear"]) if f in host]
            if host != want or leaked:
                bad.append("%s -> %r %r" % (v["why"], host, leaked))
        self.assertEqual([], bad)

    def test_r32a2_every_vector_with_an_exact_py_output_gets_it(self):
        """R32a''' (2026-10-22): a vector carrying `py` pins the EXACT helper
        output -- the restored sentence punctuation (`'`, `"`, `<`, `>`
        included, D-SINK-33) and the accepted costs that are seen rather
        than described: D-SINK-34, a space inside a password ends the run,
        one split vector and no other (since the review of 4d13d71 the other
        five delimiters end it before the `@`, and the token is withheld
        whole, one vector each); D-SINK-35. Every
        other union member inside a password has a vector asserting the
        HOST and never the username (D-SINK-36: under R32a'' this helper
        printed `http://myuser<U+FEFF>ss@prov.test/live/1.ts`). The node
        suite reads `js` the same way."""
        exact = [v for v in self.vectors() if "py" in v]
        self.assertGreaterEqual(len(exact), 20)
        bad = ["%s -> %r" % (v["why"], helper.redact_urls(v["text"])) for v in exact
               if helper.redact_urls(v["text"]) != v["py"]]
        self.assertEqual([], bad)
        # The review of 4d13d71: a space is the one delimiter whose split
        # still prints (D-SINK-34); the other five end the URL's run before
        # its `@`, so the URL holds the colon and not the `@`, and the token
        # is withheld whole.
        # D-SINK-133 (2026-12-18; the lead's call J162 under the owner's
        # standing authority of 2026-11-09): D-SINK-34 NARROWED -- the space
        # vector's run reads host and port `myuser:pa`, which the authority
        # reader refuses, so its host is withheld where it was `myuser`; the
        # text after the space still prints.
        self.assertTrue(any(v.get("accepted") == "D-SINK-34" and "pa ss@" in v["text"] and v["host"] == helper.HOST_WITHHELD
                            and "myuser" in v["mustNotAppear"] for v in exact))
        for ch in ["\t", "\n", "\x0b", "\x0c", "\r"]:
            self.assertTrue(any("accepted" not in v and "pa" + ch + "ss@" in v["text"] and v["host"] == helper.HOST_WITHHELD
                                and v["py"] == "Failed to open [host withheld]." for v in exact), repr(ch))
        self.assertEqual(1, sum(1 for v in exact if v.get("accepted") == "D-SINK-34"))
        for ch in ["\ufeff", "\x85", "\x1c", "\x1d", "\x1e", "\x1f", "\u2028", "\xa0"]:
            self.assertTrue(any("accepted" not in v and "pa" + ch + "ss@" in v["text"] and v["host"] == "prov.test"
                                and v["py"] == "Failed to open http://prov.test." and "myuser" in v["mustNotAppear"]
                                for v in exact), repr(ch))
        for ch in ["'", '"', "<", ">"]:
            self.assertTrue(any("pa" + ch + "ss@" in v["text"] and v["host"] == "prov.test" for v in exact), ch)
        self.assertTrue(any(v.get("accepted") == "D-SINK-35" and v["host"] == "user.name" for v in self.vectors()))

    def test_r32a2_one_whitespace_class_shared_with_the_model(self):
        """R32a''' (D-SINK-36; R32a'' before it, D-SINK-32, D-SINK-33): TWO
        classes for two purposes. A READER refuses the union: _URL_SPACE
        (validate_source_url) matches exactly URL_SPACE_CHARS, the union of
        JS \\s, Python \\s and U+FEFF enumerated as `codePoints` in
        tests/fixtures/url-whitespace.json. A REDACTOR delimits at ASCII:
        the run (_URL_TAIL_RE) and the authority (_URL_DELIMITER) of a
        free-text URL end at URL_DELIMITER_CHARS, the six `delimiters` in
        the same file, and at nothing else. The node suite holds
        Model.isUrlSpaceAt and Model.isUrlDelimiterAt to the same file.
        Every code point of the whole range is asked, so each class is
        exactly its list. Lane-bounds-s3's helper had two classes the
        wrong way round (a password holding U+FEFF printed the username);
        lane-bounds-s4's ended the run at the union and printed the
        username and the tail for U+FEFF where 0.14.3 printed the host."""
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "fixtures", "url-whitespace.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        want = {int(e["code"][2:], 16) for e in doc["codePoints"]}
        delims = {int(e["code"][2:], 16) for e in doc["delimiters"]}
        self.assertEqual(len(want), doc["unionCount"])
        self.assertEqual(len(delims), doc["delimiterCount"])
        self.assertEqual(sorted(ord(c) for c in helper.URL_SPACE_CHARS), sorted(want))
        self.assertEqual(sorted(ord(c) for c in helper.URL_DELIMITER_CHARS), sorted(delims))
        self.assertTrue(all(c < 0x80 for c in delims))
        wrong = [hex(c) for c in range(0x110000)
                 if (helper._URL_SPACE.match(chr(c)) is not None) != (c in want)]
        self.assertEqual([], wrong[:8])
        delim_wrong = [hex(c) for c in range(0x110000)
                       if (helper._URL_DELIMITER.match(chr(c)) is not None) != (c in delims)]
        self.assertEqual([], delim_wrong[:8])
        # The run's class is the exact complement of the delimiters.
        tail_wrong = [hex(c) for c in range(0x110000)
                      if (helper._URL_TAIL_RE.match(chr(c)) is not None) == (c in delims)]
        self.assertEqual([], tail_wrong[:8])
        py_space = {c for c in range(0x110000) if re.match(r"\s", chr(c))}
        self.assertTrue(delims < py_space < want)
        self.assertEqual(sorted(want - py_space), [0xFEFF])
        # Every union member that is not a delimiter is URL text: inside a
        # password the host prints; after a URL it is copied through.
        split = [hex(c) for c in sorted(want - delims)
                 if helper.redact_urls("x http://myuser:pa%sss@h.test/x y" % chr(c)) != "x http://h.test y"]
        self.assertEqual([], split)
        # D-SINK-133 (2026-12-18; the lead's calls J144 and J147 under the
        # owner's standing authority of 2026-11-09): the run still goes on
        # through each of them, and the host and port it reads,
        # `h.test<c>next`, are refused by the authority reader, so the host is
        # withheld where it printed whole; a run that ENDED at one would
        # print `http://h.test` and the rest.
        swallowed = [hex(c) for c in sorted(want - delims)
                     if helper.redact_urls("see http://h.test%snext" % chr(c)) != "see http://" + helper.HOST_WITHHELD]
        self.assertEqual([], swallowed)
        for c in sorted(delims):
            self.assertEqual(helper.redact_urls("http://u:p@h.test/x%sSECRET@tail" % chr(c)), "http://h.test%sSECRET@tail" % chr(c), hex(c))
        # Quotes and angle brackets are trailing punctuation, not run ends.
        self.assertEqual(helper._TRAILING_PUNCTUATION, ".,;:!?)]'\"<>")
        for ch in "'\"<>":
            self.assertNotIn(ch, helper.URL_SPACE_CHARS)
            self.assertNotIn(ch, helper.URL_DELIMITER_CHARS)
            self.assertEqual(helper.redact_urls("x http://u:pa%sss@h.test/x y" % ch), "x http://h.test y", ch)
        for ch in "'\"<>.":
            self.assertEqual(helper.redact_urls("%shttp://u:p@h.test/x%s" % (ch, ch)), "%shttp://h.test%s" % (ch, ch), ch)

    def test_r32a2_the_second_arm_of_the_predicate(self):
        """R32a'' (D-SINK-35 narrowed): a NON-NUMERIC port -- a `:` after the
        authority's last `@` whose text, up to `;`, `=` or `&`, is non-empty
        and not all digits -- followed by a later `@` withholds, dotted host
        or not; a numeric or empty port, a bracketed literal and a value
        with no later `@` do not. The residual, stated: a dotted username
        before a digits-only password prefix prints as the host."""
        for url in ["http://user.name:pa/ss@h.test/x", "http://me@mail.test:pa/ss@h.test/x", "http://h.test:pa/me@x.test/y",
                    "http://h.test:8080x/me@x.test/y", "http://h.test:p?me@x", "http://me@mail.test:pa&x=1/ss@h.test/x",
                    "http://:pa/me@x", "http://h.test:pa;x=1/me@x"]:
            self.assertTrue(helper.host_withheld(url), url)
            self.assertEqual(helper.redact_urls(url), "http://" + helper.HOST_WITHHELD, url)
        for url in ["http://user.name:2024/ab@host/x", "http://h.test:/me@x.test/y", "http://[::1]:pa/me@x", "http://h.test:pa/ss",
                    "http://h.test:;=&/a@b", "http://me@mail.test:pa/ss y@z", "http://user.name:2024&p=x/a@b"]:
            self.assertFalse(helper.host_withheld(url), url)
        self.assertEqual(helper.redact_urls("http://user.name:2024/ab@host/x"), "http://user.name")
        self.assertEqual(helper.fallback_channel_name("http://user.name:pa/ss@h.test/x", "channel"), "Stream")
        self.assertEqual(helper.validate_source_url("http://h.test:pa/me@x.test/y")["code"], "invalid")

    def test_the_shared_fixture_still_carries_the_case_that_started_it(self):
        texts = [v["text"] for v in self.vectors()]
        self.assertGreaterEqual(len(texts), 8)
        self.assertTrue(any("qa@pass" in t for t in texts),
                        "the doubled-@ vector is the reason this fixture exists")


if __name__ == "__main__":
    unittest.main()


class StateReaderParityTest(unittest.TestCase):
    """D-SINK-23, second half (PARITY, 2026-10-24): the helper's normalize_source
    and Model.parseState read a STORED url the same way -- validated as origin
    `cli`, the record keeping the validated form, a url that fails dropping
    the record, epgUrl cleared rather than dropped. The shared fixture is
    tests/fixtures/state-reader-urls.json; tests/Model.test.js runs the same
    rows through the JS reader. This is the python half; it was green before
    the JS half changed, which is the point: the fixture is what the shell now
    has to match."""

    def test_normalize_state_reads_every_fixture_row_as_the_fixture_says(self):
        # [2026-12-12, D-SRC-78 (the marketplace maintainer's finding on
        # #18100 against 0.22.0): the rows that pinned the DROP now pin the
        # keeping -- a record whose url fails is kept for repair, exactly as
        # stored, and a refused guide url is kept beside its record. Seen red
        # on the lane's base, which dropped and cleared them.]
        fixture = FIXTURES / "state-reader-urls.json"
        self.assertTrue(fixture.exists(), "tests/fixtures/state-reader-urls.json is missing")
        cases = json.loads(fixture.read_text(encoding="utf-8"))["cases"]
        self.assertGreaterEqual(len(cases), 15)
        self.assertGreaterEqual(sum(1 for c in cases if c["as"] == "repair"), 4)
        self.assertGreaterEqual(sum(1 for c in cases if c["as"] == "valid" and c["url"] != c["outUrl"]), 4)
        self.assertGreaterEqual(sum(1 for c in cases if c["as"] == "valid" and c.get("outEpgUrlKept", "")), 2)
        for c in cases:
            record = {"key": "aaaaaaa1", "url": c["url"], "epgUrl": c["epgUrl"], "kind": "http", "label": "",
                      "labelCustom": False, "origin": "guide", "addedAt": 1, "lastUsed": 1, "fetchedAt": 0,
                      "channelCount": 0, "groupCount": 0}
            state = helper.normalize_state({"version": 2, "cacheLayout": 2, "sources": [record]})
            sources, repair = state["sources"], state.get("repairSources", [])
            if c["as"] == "valid":
                self.assertEqual((len(sources), len(repair)), (1, 0), c["why"])
                self.assertEqual(sources[0]["url"], c["outUrl"], c["why"])
                self.assertEqual(sources[0]["epgUrl"], c["outEpgUrl"], c["why"])
                self.assertEqual(sources[0]["kind"], c["kind"], c["why"])
                self.assertEqual(sources[0].get("epgUrlKept", ""), c.get("outEpgUrlKept", ""), c["why"])
            else:
                self.assertEqual((len(sources), len(repair)), (0, 1), c["why"])
                self.assertEqual((repair[0]["url"], repair[0]["epgUrl"]), (c["url"], c["epgUrl"]), c["why"])
            # and the writer puts every record back, exactly as stored
            written = helper.state_as_written(state)["sources"] if hasattr(helper, "state_as_written") else sources
            self.assertEqual(len(written), 1, c["why"])
            if c["as"] == "repair":
                self.assertEqual(written[0]["url"], c["url"], c["why"])


class CasefoldDiffPinTest(unittest.TestCase):
    """D-SRC-12 (the optional pin, 2026-10-24). The two mirrors fold a host
    and a label with their own runtime's Unicode tables (`host.lower()`
    here, `host.toLowerCase()` in the model), and the tables disagree on 28
    code points today (three Latin Extended-D letters and the 25 Medefaidrin
    capitals) -- a node-vs-CPython version fact, accepted on the board
    because no provider host carries them and ASCII-only folding would stop
    folding every Cyrillic or Greek capital a user types. What this pins is
    that the DISAGREEMENT SET is known: tests/fixtures/casefold-diff.json
    holds each runtime's whole non-identity lowering table (every code point
    whose lower() is not itself, surrogates excluded) and the set where the
    two differ. This half asserts CPython's table equals the fixture's
    python table, recomputes the diff from the fixture's two tables and
    asserts it equals the pinned set, and runs every pinned code point
    through the shipping validator and label_key, so the join is a call.
    tests/Model.test.js is the node half. A runtime whose tables move goes
    red here rather than being discovered as two cache directories for one
    source. The suite WRITES its own half of the fixture only under
    CASEFOLD_FIXTURE_REWRITE=1 (the node suite likewise); without the flag
    it reads and pins."""

    FIXTURE = FIXTURES / "casefold-diff.json"

    @staticmethod
    def code_point_name(cp):
        return "U+%04X" % cp

    @classmethod
    def own_table(cls):
        table = {}
        for cp in range(0, 0x110000):
            if 0xD800 <= cp <= 0xDFFF:
                continue
            ch = chr(cp)
            low = ch.lower()
            if low != ch:
                table[cls.code_point_name(cp)] = " ".join(cls.code_point_name(ord(c)) for c in low)
        return table

    @staticmethod
    def diff_of(python_table, node_table):
        keys = set(python_table) | set(node_table)
        return sorted((k for k in keys if python_table.get(k) != node_table.get(k)), key=lambda k: int(k[2:], 16))

    def test_the_disagreement_set_is_pinned_and_reaches_the_validator(self):
        import unicodedata
        own = self.own_table()
        if os.environ.get("CASEFOLD_FIXTURE_REWRITE") == "1":
            data = json.loads(self.FIXTURE.read_text(encoding="utf-8")) if self.FIXTURE.exists() else {}
            data.setdefault("node", {"runtime": "", "lower": {}})
            data["python"] = {"runtime": "CPython %s, unicodedata %s" % (sys.version.split()[0], unicodedata.unidata_version), "lower": own}
            data["diff"] = self.diff_of(own, data["node"]["lower"])
            data["_comment"] = [
                "D-SRC-12: the code points where CPython's str.lower and node's toLowerCase disagree.",
                "`python.lower` and `node.lower` are each runtime's whole non-identity lowering table over",
                "U+0000..U+10FFFF (surrogates excluded): code point -> the code points of its lower form.",
                "`diff` is where the two tables differ; both suites recompute it from the two tables and pin it.",
                "Written by the suite that owns each half under CASEFOLD_FIXTURE_REWRITE=1:",
                "  CASEFOLD_FIXTURE_REWRITE=1 python3 -m unittest discover -s tests -p test_helper.py",
                "  CASEFOLD_FIXTURE_REWRITE=1 node tests/Model.test.js",
                "and read, never written, otherwise. ASCII only.",
            ]
            self.FIXTURE.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        self.assertTrue(self.FIXTURE.exists(), "tests/fixtures/casefold-diff.json is missing")
        data = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        python_table = data["python"]["lower"]
        node_table = data["node"]["lower"]
        self.assertGreater(len(python_table), 1000)
        self.assertGreater(len(node_table), 1000)
        # (1) this runtime's table is the one the fixture holds
        self.assertEqual(own, python_table, "CPython's lowering table moved: re-run under CASEFOLD_FIXTURE_REWRITE=1 and re-read the diff")
        # (2) the disagreement set is exactly the pinned one
        diff = self.diff_of(python_table, node_table)
        self.assertEqual(diff, data["diff"])
        self.assertEqual(len(diff), 28)
        self.assertIn("U+A7CE", diff)
        self.assertIn("U+16EA0", diff)
        # (3) every pinned code point reaches the shipping folders as a call.
        # D-SINK-136 (2026-12-19; the lead's call J194 under the owner's
        # standing authority of 2026-11-09): a host holds beyond ASCII only
        # a letter, a mark or a digit BOTH runtimes know, and all 28 are
        # letters this CPython's Unicode leaves unassigned, so the validator
        # refuses each in both mirrors (the host half of the disagreement is
        # closed); the label folder still reads them, as before.
        for name in diff:
            cp = int(name[2:], 16)
            ch = chr(cp)
            want = "".join(chr(int(c[2:], 16)) for c in python_table.get(name, name).split(" "))
            checked = helper.validate_source_url("http://" + ch + ".test/", origin="cli")
            self.assertEqual((checked["ok"], checked["code"]), (False, "invalid"), name)
            self.assertEqual(helper.read_authority(ch + ".test")["why"], "letter", name)
            self.assertEqual(helper.label_key(ch), want, name)



class BadUrlReplyNamesNoHostTest(unittest.TestCase):
    """D-SINK-132 (the lead's call J57, 2026-12-13): the `playlist` and `epg`
    verbs' reply to an address the validator refuses (`bad_url`) printed a
    `sourceHost` read from the refused text -- the whole percent-encoded
    credential for an encoded authority, the user name for a semicolon
    shape -- in the reply and in the status file written from it. A refused
    address has no host; every other error code prints what it printed.

    The helper runs as a subprocess, the way a terminal runs it, through a
    runner that first replaces the resolver and every connect with a
    function that raises and counts, so no name is looked up and nothing
    connects: the count is asserted to be zero."""

    RUNNER = (
        "import os, socket, sys, runpy\n"
        "calls = []\n"
        "def refuse(*a, **k):\n"
        "    calls.append(1)\n"
        "    raise OSError('the test refuses the network')\n"
        "socket.getaddrinfo = refuse\n"
        "socket.create_connection = refuse\n"
        "socket.socket.connect = lambda self, *a: refuse()\n"
        "socket.socket.connect_ex = lambda self, *a: refuse()\n"
        "helper = sys.argv[1]\n"
        "sys.argv = [helper] + sys.argv[2:]\n"
        "try:\n"
        "    runpy.run_path(helper, run_name='__main__')\n"
        "finally:\n"
        "    open(os.environ['NET_CALLS_FILE'], 'w').write(str(len(calls)))\n"
    )
    PIECES = ("usertoken", "passtoken", "USERTOKEN", "PASSTOKEN", "%3a", "%3A", "%40")

    def run_verb(self, verb, url):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ)
            env["OMARCHY_IPTV_URL"] = url
            env["NET_CALLS_FILE"] = os.path.join(tmp, "net-calls")
            cache = os.path.join(tmp, "cache")
            os.mkdir(cache, 0o700)
            completed = subprocess.run([sys.executable, "-I", "-c", self.RUNNER, str(HELPER), verb, "--cache-dir", cache],
                                       capture_output=True, text=True, env=env, timeout=60)
            status_file = pathlib.Path(cache) / ("%s-status.json" % verb)
            status_text = status_file.read_text(encoding="utf-8") if status_file.exists() else ""
            calls = pathlib.Path(env["NET_CALLS_FILE"]).read_text(encoding="utf-8")
            return completed, status_text, calls

    def test_bad_url_reply_and_status_name_no_host(self):
        shapes = ("http://USERTOKEN%3APASSTOKEN%40cdn.example.test/x",
                  "http://USERTOKEN;PASSTOKEN.example.test/x.m3u")
        for verb in ("playlist", "epg"):
            for url in shapes:
                with self.subTest(verb=verb, url=url):
                    self.check_refused(verb, url)

    def test_d_sink_135_too_long_and_a_refused_scheme_name_no_host(self):
        """D-SINK-135 (2026-12-18; the lead's calls J150, J151 and J154 under
        the owner's standing authority of 2026-11-09): J57's guard read
        `bad_url` alone, and the validator refuses an address past 2,048
        characters as `too_long` before it reads the authority, and an ftp
        address as `unsupported_scheme`. Both replies and both status files
        then named the host the reader took from the refused text -- the
        percent-encoded credential, the user name, `local file` for ftp.
        The readers now name no host from refused text on any code, so the
        reply's `sourceHost` is "" on each, with no caller guard needed.
        Red on fb7eec35 for all eight (the too_long shapes print the encoded
        credential or `usertoken`; ftp prints `local file`)."""
        pad = "x" * 2100
        shapes = (("http://USERTOKEN%3APASSTOKEN%40cdn.example.test/" + pad, "too_long"),
                  ("http://USERTOKEN;PASSTOKEN.example.test/" + pad, "too_long"),
                  ("http://USERTOKEN:PASSTOKEN/" + pad, "too_long"),
                  ("ftp://USERTOKEN:PASSTOKEN@cdn.example.test/x", "unsupported_scheme"))
        for verb in ("playlist", "epg"):
            for url, code in shapes:
                with self.subTest(verb=verb, url=url[:48], code=code):
                    self.check_refused(verb, url, code)

    def check_refused(self, verb, url, code="bad_url"):
        completed, status_text, calls = self.run_verb(verb, url)
        label = "%s %s" % (verb, url[:64])
        self.assertEqual(completed.returncode, 1, label)
        reply = json.loads(completed.stdout.strip().splitlines()[-1])
        self.assertEqual(reply["error"]["code"], code, label)
        self.assertEqual(reply["sourceHost"], "", label)
        self.assertTrue(status_text, label)
        self.assertEqual(json.loads(status_text)["sourceHost"], "", label)
        for piece in self.PIECES:
            self.assertNotIn(piece, completed.stdout, label)
            self.assertNotIn(piece, completed.stderr, label)
            self.assertNotIn(piece, status_text, label)
        self.assertEqual(calls, "0", label)

    def test_another_error_code_still_names_its_host(self):
        # The control: an address the validator accepts and the stubbed
        # network refuses is `network`, and names its host as before.
        completed, status_text, calls = self.run_verb("playlist", "http://u:SYNTHPW@cdn.example.test/x.m3u")
        reply = json.loads(completed.stdout.strip().splitlines()[-1])
        self.assertEqual(reply["error"]["code"], "network")
        self.assertEqual(reply["sourceHost"], "cdn.example.test")
        self.assertEqual(json.loads(status_text)["sourceHost"], "cdn.example.test")
        self.assertNotIn("SYNTHPW", completed.stdout + completed.stderr + status_text)
        self.assertNotEqual(calls, "0")


class BomLedUrlTest(unittest.TestCase):
    """D-SINK-138 (2026-12-19; the lead's call J175 under the owner's
    standing authority of 2026-11-09): the validator takes one leading
    byte-order mark off a URL (SR15) and url_from and resolve_source did
    not, so a typed `--url` or $OMARCHY_IPTV_URL that started with U+FEFF
    was fetched as its http source while source_host read the text with the
    mark as `local file`. channels.json said `sourceHost` `local file` and
    `sourcePort` null, so play time (cached_source) judged a remote
    playlist's channels as a local file's and skipped D-SINK-101's lookup,
    and the parse refused the playlist's own-port channel. Both readers now
    go through url_edges_off, the validator's own edges. Over the suite's
    loopback server (127.0.0.1, nothing looked up), the run with the mark
    must equal the run without it. Red on 97e960e3: `local file`, null and
    one channel where the plain run reads 127.0.0.1, its port and two.

    J190 (2026-12-19; the lead's call under the owner's standing authority
    of 2026-11-09, which completes J175): url_edges_off is not idempotent,
    and url_from, resolve_source and the validator each took the edges, so
    a text a second pass changes -- two or three marks, a mark after an
    edge space, mark-space-mark, mark-NBSP-mark -- was fetched on 04db250e
    and cached as `local file` (or ""), where both validators refuse it.
    url_edges_once takes them exactly once, and hands such a text on as
    typed, for the validator to refuse at resolve_source, before any
    request: the reply and the status file say the validator's own answer
    and name no host."""

    BOM = chr(0xFEFF)
    NBSP = chr(0xA0)
    NOW = "1797638400"
    GUIDE = (b'<?xml version="1.0"?><tv><channel id="a.test"><display-name>Alpha</display-name></channel>'
             b'<programme start="20261219000000 +0000" stop="20261230000000 +0000" channel="a.test">'
             b'<title>T</title></programme></tv>\n')

    @classmethod
    def accepted(cls, url):
        # What the validator reads as the URL itself: one mark, and one mark
        # before a no-break space with a CR LF after.
        return [("mark", cls.BOM + url), ("mark NBSP .. CR LF", cls.BOM + cls.NBSP + url + "\r\n")]

    @classmethod
    def refused(cls, url):
        # (spelling, text, what the verb answers): a second pass would change
        # the first five, and the validators refuse them as `scheme`; a mark
        # inside the text is no edge, and they refuse it as `invalid`.
        m, nb = cls.BOM, cls.NBSP
        return [("two marks", m + m + url, "unsupported_scheme"),
                ("three marks", m + m + m + url, "unsupported_scheme"),
                ("space mark", " " + m + url, "unsupported_scheme"),
                ("mark space mark", m + " " + m + url, "unsupported_scheme"),
                ("mark NBSP mark", m + nb + m + url, "unsupported_scheme"),
                ("mark in the middle", url[:-4] + m + url[-4:], "bad_url")]

    def serve_guide(self, handler):
        self.hits += 1
        handler.send_response(200)
        handler.send_header("Content-Type", "application/xml")
        handler.send_header("Content-Length", str(len(self.GUIDE)))
        handler.end_headers()
        handler.wfile.write(self.GUIDE)

    @staticmethod
    def serve_two_channels(handler):
        # One channel on the playlist's own host and port, which a loopback
        # playlist may list (D-SINK-40), and one elsewhere, never looked up.
        port = handler.server.server_address[1]
        body = ("#EXTM3U\n#EXTINF:-1,Own port\nhttp://127.0.0.1:%d/live/1.ts\n"
                "#EXTINF:-1,Elsewhere\nhttp://stream.example.test/x.m3u8\n" % port).encode("ascii")
        handler.send_response(200)
        handler.send_header("Content-Type", "audio/x-mpegurl")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    def setUp(self):
        self.hits = 0
        self.server = LocalHttp({"/list.m3u": self.serve_two_channels, "/guide.xml": self.serve_guide})
        self.addCleanup(self.server.close)

    def fetch(self, url, through):
        with tempfile.TemporaryDirectory() as tmp:
            if through == "argv":
                code, reply, _ = run("playlist", "--url", url, "--cache-dir", tmp)
            else:
                code, reply, _ = run("playlist", "--cache-dir", tmp, env={"OMARCHY_IPTV_URL": url})
            folder = pathlib.Path(tmp)
            status = json.loads((folder / "playlist-status.json").read_text(encoding="utf-8"))
            written = json.loads((folder / "channels.json").read_text(encoding="utf-8"))
        for doc in (reply, status):
            doc.pop("fetchedAt", None)
            doc.pop("durationMs", None)
        written.pop("generatedAt", None)
        return code, reply, status, written

    def test_a_mark_led_url_reads_as_the_url_without_it(self):
        url = self.server.url("/list.m3u")
        for through in ("argv", "environment"):
            with self.subTest(through=through):
                plain = self.fetch(url, through)
                # The plain run is what the comparison means: it names the
                # loopback host and port and keeps both channels.
                self.assertEqual(plain[0], 0)
                self.assertEqual(plain[1]["sourceHost"], "127.0.0.1")
                self.assertEqual((plain[3]["sourceHost"], plain[3]["sourcePort"], plain[3]["count"]),
                                 ("127.0.0.1", self.server.port, 2))
                for spelling, text in self.accepted(url):
                    with self.subTest(spelling=spelling):
                        self.assertEqual(self.fetch(text, through), plain)

    def run_verb(self, verb, url, through, folder):
        # The verb as a subprocess over the loopback server; -> its exit
        # code, its reply, its status file, the file it writes (channels.json
        # or the guide window, None when absent) and the paths it requested.
        args = [verb, "--cache-dir", folder] + (["--force", "--now", self.NOW] if verb == "epg" else [])
        self.server.seen.clear()
        if through == "argv":
            code, reply, _ = run(*args, "--url", url)
        else:
            code, reply, _ = run(*args, env={"OMARCHY_IPTV_URL": url})
        requested = sorted(self.server.seen)
        folder = pathlib.Path(folder)
        status = json.loads((folder / ("playlist-status.json" if verb == "playlist" else "epg-status.json"))
                            .read_text(encoding="utf-8"))
        written = folder / ("channels.json" if verb == "playlist" else "epg-window.txt")
        written = written.read_text(encoding="utf-8") if written.exists() else None
        return code, reply, status, written, requested

    def test_the_guide_verb_reads_a_mark_led_url_as_the_url_without_it(self):
        url = self.server.url("/guide.xml")
        for through in ("argv", "environment"):
            runs = []
            for text in [url] + [text for _, text in self.accepted(url)]:
                with tempfile.TemporaryDirectory() as tmp:
                    code, reply, status, written, requested = self.run_verb("epg", text, through, tmp)
                for doc in (reply, status):
                    doc.pop("durationMs", None)
                runs.append((code, reply, status, written, requested))
            with self.subTest(through=through):
                self.assertEqual(runs[0][0], 0)
                self.assertEqual((runs[0][1]["sourceHost"], runs[0][2]["sourceHost"]), ("127.0.0.1", "127.0.0.1"))
                self.assertEqual(runs[0][4], ["/guide.xml"])
                for run_ in runs[1:]:
                    self.assertEqual(run_, runs[0])

    def test_a_text_a_second_pass_would_change_is_refused_before_any_request(self):
        for verb, path in (("playlist", "/list.m3u"), ("epg", "/guide.xml")):
            url = self.server.url(path)
            for spelling, text, answer in self.refused(url):
                # The validators' own answer, at both origins, mapped as
                # resolve_source maps it: what the reply must say.
                for origin in ("cli", "form"):
                    verdict = helper.validate_source_url(text, origin)
                    self.assertFalse(verdict["ok"], (spelling, origin))
                    self.assertEqual(helper._RESOLVE_CODES.get(verdict["code"], verdict["code"]), answer, (spelling, origin))
                for through in ("argv", "environment"):
                    with self.subTest(verb=verb, spelling=spelling, through=through):
                        with tempfile.TemporaryDirectory() as tmp:
                            code, reply, status, written, requested = self.run_verb(verb, text, through, tmp)
                        self.assertEqual(code, 1)
                        self.assertEqual((reply["ok"], reply["error"]["code"]), (False, answer))
                        self.assertEqual((status["ok"], status["error"]["code"]), (False, answer))
                        self.assertEqual((reply["sourceHost"], status["sourceHost"]), ("", ""))
                        self.assertNotIn("127.0.0.1", json.dumps(reply) + json.dumps(status))
                        self.assertEqual(requested, [])
                        self.assertIsNone(written)

    def test_a_refused_guide_text_names_no_host_over_a_cached_window(self):
        # The guide verb keeps its cached window when a refetch is refused;
        # the refusal still names no host, the cached window's included.
        url = self.server.url("/guide.xml")
        with tempfile.TemporaryDirectory() as tmp:
            code, reply, _, window, _ = self.run_verb("epg", url, "argv", tmp)
            self.assertEqual((code, reply["sourceHost"]), (0, "127.0.0.1"))
            for spelling, text, answer in self.refused(url):
                for through in ("argv", "environment"):
                    with self.subTest(spelling=spelling, through=through):
                        code, reply, status, written, requested = self.run_verb("epg", text, through, tmp)
                        self.assertEqual((code, reply["error"]["code"], status["error"]["code"]), (1, answer, answer))
                        self.assertEqual((reply["sourceHost"], status["sourceHost"]), ("", ""))
                        self.assertEqual((reply["stale"], status["stale"]), (True, True))
                        self.assertEqual(requested, [])
                        self.assertEqual(written, window)

    def test_url_from_hands_on_a_fixed_point_or_the_text_as_typed(self):
        # Every row, through both branches: url_from's output is either a
        # fixed point of url_edges_off -- the validator then reads exactly
        # it, and answers on it as on the typed text -- or, where a second
        # pass would change it, the typed text unchanged, which both
        # validators and resolve_source refuse. Read twice, it is the same.
        url = "http://h.test/a.m3u"
        ns = argparse.Namespace
        fixed = {"plain": url}
        fixed.update(self.accepted(url))
        typed = {spelling: text for spelling, text, answer in self.refused(url) if answer == "unsupported_scheme"}
        rows = dict(fixed)
        rows.update(typed)
        rows["mark in the middle"] = self.refused(url)[-1][1]
        for spelling, raw in rows.items():
            for branch in ("argv", "environment"):
                with self.subTest(spelling=spelling, branch=branch):
                    if branch == "argv":
                        out = helper.url_from(ns(url=raw))
                    else:
                        with mock.patch.dict(os.environ, {"OMARCHY_IPTV_URL": raw}):
                            out = helper.url_from(ns(url=""))
                    self.assertEqual(helper.url_from(ns(url=out)), out)
                    if spelling in typed:
                        self.assertEqual(out, raw)
                        for origin in ("cli", "form"):
                            self.assertFalse(helper.validate_source_url(out, origin)["ok"], origin)
                        with self.assertRaises(helper.HelperError) as caught:
                            helper.resolve_source(out)
                        self.assertEqual(caught.exception.code, "unsupported_scheme")
                        self.assertNotIn("h.test", caught.exception.message)
                    else:
                        # J231: the validator reads a URL through
                        # url_edges_off (the removed _sanitize_url_input was
                        # its edges and a cap), so this row is its read.
                        self.assertEqual(helper.url_edges_off(out), out)
                        for origin in ("cli", "form"):
                            self.assertEqual(helper.validate_source_url(out, origin), helper.validate_source_url(raw, origin))
                        if spelling in fixed:
                            self.assertEqual(out, url)

    def test_the_rule_is_sound_over_every_short_spelling(self):
        # Up to three leading pieces of mark, space, NBSP and tab, and a
        # trailing piece, around an http URL, an absolute path and a home
        # path: what url_edges_once hands on is a fixed point the validator
        # answers on as on the typed text, or the typed text, refused.
        pieces = [self.BOM, " ", self.NBSP, "\t"]
        heads = [""] + pieces + [a + b for a in pieces for b in pieces] + [a + b + c for a in pieces for b in pieces for c in pieces]
        for base in ("http://h.test/a.m3u", "/srv/tv/a.m3u", "~/tv/a.m3u"):
            for head in heads:
                for tail in ("", "\n", " ", self.BOM):
                    raw = head + base + tail
                    out = helper.url_edges_once(raw)
                    self.assertEqual(helper.url_edges_once(out), out, ascii(raw))
                    if helper.url_edges_off(out) == out:
                        for origin in ("cli", "form"):
                            self.assertEqual(helper.validate_source_url(out, origin), helper.validate_source_url(raw, origin), ascii(raw))
                    else:
                        self.assertEqual(out, raw)
                        for origin in ("cli", "form"):
                            self.assertFalse(helper.validate_source_url(raw, origin)["ok"], ascii(raw))

    def test_the_state_readers_keep_for_repair_what_url_from_hands_on_as_typed(self):
        # A stored url is the validator's normalized form, a fixed point that
        # opens with no mark; the texts url_from hands on as typed are the
        # ones both state readers keep for repair, never fetched (D-SRC-78).
        url = "http://h.test/a.m3u"
        key = helper.allocate_source_key([], url)
        ns = argparse.Namespace
        rows = [("plain", url)] + self.accepted(url)[:1] + [(spelling, text) for spelling, text, answer in self.refused(url)
                                                              if answer == "unsupported_scheme"]
        for spelling, raw in rows:
            with self.subTest(spelling=spelling):
                usable = helper.normalize_source({"key": key, "url": raw})
                if helper.url_from(ns(url=raw)) == raw and raw != url:
                    self.assertIsNone(usable)
                    self.assertIsNotNone(helper.repair_source({"key": key, "url": raw}))
                else:
                    self.assertEqual(usable["url"], url)
                    self.assertEqual(helper.url_edges_off(usable["url"]), usable["url"])

    def test_url_from_takes_exactly_the_validator_s_edges_on_both_branches(self):
        url = "http://h.test/a.m3u"
        bom = self.BOM
        ns = argparse.Namespace
        with mock.patch.dict(os.environ, {"OMARCHY_IPTV_URL": bom + " " + url + "\n"}):
            self.assertEqual(helper.url_from(ns(url=bom + url)), url)
            self.assertEqual(helper.url_from(ns(url="")), url)
            # A --url of nothing but the validator's edges is absent.
            self.assertEqual(helper.url_from(ns(url=bom + " \t")), url)
        with mock.patch.dict(os.environ, {"OMARCHY_IPTV_URL": bom + url}):
            self.assertEqual(helper.url_from(ns(url="")), url)
        # One mark, and only where it opens the text. J190: where a second
        # pass would take another, the text is handed on as typed, for the
        # validator to refuse; a mark at the end is no edge, and stays.
        for raw, want in ((bom + bom + url, bom + bom + url), (" " + bom + url, " " + bom + url),
                          (bom + chr(0xA0) + url + "\r\n", url), (url + bom, url + bom)):
            with self.subTest(raw=ascii(raw)):
                self.assertEqual(helper.url_from(ns(url=raw)), want)
        for raw in (bom + chr(0xA0) + url + "\r\n", url + bom):
            self.assertEqual(helper.url_from(ns(url=raw)), helper.url_edges_off(raw))
        # A --url handed on as typed is not absent: the environment is not
        # read in its place.
        with mock.patch.dict(os.environ, {"OMARCHY_IPTV_URL": url}):
            self.assertEqual(helper.url_from(ns(url=bom + bom)), bom + bom)

    def test_resolve_source_reads_a_home_path_behind_the_mark(self):
        # The validator reads `~/tv/a.m3u` behind the mark; resolve_source
        # expands a leading `~` only once the mark is off.
        self.assertEqual(helper.resolve_source(self.BOM + "~/tv/a.m3u"), ("file", os.path.expanduser("~/tv/a.m3u")))
