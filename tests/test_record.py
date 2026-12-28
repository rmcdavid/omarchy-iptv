"""Recording the current channel (M2-06): the rules in the helper's part
bin/helper/13-record.py and the two verbs that only read, `recordings list`
and `recordings dir` (docs/ARCHITECTURE-RECORDING.md sections 4, 5, 6 and
2.7; its section 10 numbers the unit rows named in the test names here).

  U1   the name rule, from tests/fixtures/record-names.json
  U2   the name reader, and a scan that follows no link
  U3   the folder rules over canned mount tables and a canned filesystem,
       and a default access control list on a real folder
  U10  the replies of the two verbs through REPLY_READINGS; no id in them
  U11  record_osd_text, from tests/fixtures/record-osd.json
  U12  usage errors name options, never values; a refusal echoes no path
  U13  a base inside the plugin's own folders is refused (the subprocess
       half, over a copy of the shipped files, is
       tests/test_plugin_dir_untouched.py)
  U19  sizes in one unit, the settings' ranges and the helper's clamps,
       from tests/fixtures/record-amounts.json
  and the words: every reason word, detail and refusal of the document's
  tables, held to tests/fixtures/record-words.json and to the helper.

Every row calls the shipping function. Nothing here starts a player, opens
a socket or reads the network.

Run: python3 -m unittest discover -s tests -p 'test_record*.py'
"""
import contextlib
import io
import json
import os
import pathlib
import shutil
import stat
import struct
import tempfile
import time
import types
import unittest
from unittest import mock

from helper_loader import load_helper

helper = load_helper()

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
DOCUMENT = ROOT / "docs" / "ARCHITECTURE-RECORDING.md"


def fixture(name):
    # ASCII, or the read fails: a fixture is data both sides can run.
    return json.loads((FIXTURES / name).read_text(encoding="ascii"))


NAMES = fixture("record-names.json")
WORDS = fixture("record-words.json")
AMOUNTS = fixture("record-amounts.json")
OSD = fixture("record-osd.json")

WHEN = (2026, 12, 26, 21, 5, 33)
STAMP = "IPTV 2026-12-26 21.05.33"
LOGIN = "http://qqqqqq:zzzzzz@cdn.test/x"
SECRETS = ("qqqqqq", "zzzzzz")


def run(*args):
    """A verb, in process -> (exit status, the reply or None, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = helper.main(list(args))
        except SystemExit as stop:
            code = stop.code
    lines = out.getvalue().strip().splitlines()
    return code, (json.loads(lines[-1]) if lines else None), out.getvalue(), err.getvalue()


# ------------------------------------------------------------------ U1

class NameRuleTest(unittest.TestCase):
    """U1: `IPTV YYYY-MM-DD HH.MM.SS[ <channel>][ (n)].ts` (5.2)."""

    def test_u1_the_channel_part(self):
        wrong = [(row["note"], helper.record_name_part(row["name"]), row["part"])
                 for row in NAMES["parts"] if helper.record_name_part(row["name"]) != row["part"]]
        self.assertEqual(wrong, [])
        self.assertGreaterEqual(len(NAMES["parts"]), 30)

    def test_u1_the_gate_reads_the_whole_name(self):
        # J968: a login gives no channel part wherever it stands. Inside the
        # bound the gate reads all of the name; past it there is no part at
        # all, so no padding moves a login out of the gate's sight.
        made = {}
        for pad in range(0, 301):
            part = helper.record_name_part("A" * pad + " " + LOGIN)
            if part:
                made[pad] = part
        self.assertEqual(made, {})
        # The same padding with nothing behind it is a name like any other,
        # so the rows above are refused for the login and not for their size.
        self.assertEqual(helper.record_name_part("A" * 200 + " B"), "A" * 80)

    def test_u1_a_name_over_the_bound_gives_no_part(self):
        bound = NAMES["gateCodePoints"]
        self.assertEqual(helper.RECORD_NAME_GATE_CODE_POINTS, bound)
        self.assertEqual(helper.record_name_part("B" * bound), "B" * NAMES["partBytes"])
        self.assertEqual(helper.record_name_part("B" * (bound + 1)), "")
        self.assertEqual(helper.record_name(WHEN, "B" * (bound + 1)), STAMP + ".ts")

    def test_u1_file_names(self):
        for row in NAMES["files"]:
            if row.get("error"):
                with self.assertRaises(ValueError, msg=row["note"]):
                    helper.record_name(row["when"], row["name"], row["counter"])
            else:
                self.assertEqual(helper.record_name(row["when"], row["name"], row["counter"]), row["file"], row["note"])

    def test_u1_every_name_fits_shows_as_itself_and_reads_back(self):
        self.assertEqual(helper.RECORD_NAME_BYTES, NAMES["nameBytes"])
        self.assertEqual(helper.RECORD_NAME_PART_BYTES, NAMES["partBytes"])
        self.assertEqual(helper.RECORD_NAME_COUNTER_MAX, NAMES["counterMax"])
        for row in NAMES["parts"]:
            for counter in (1, NAMES["counterMax"]):
                name = helper.record_name(WHEN, row["name"], counter)
                self.assertLessEqual(len(name.encode("utf-8")), NAMES["nameBytes"], row["note"])
                self.assertLessEqual(len(helper.record_name_part(row["name"]).encode("utf-8")), NAMES["partBytes"])
                self.assertEqual(helper.shown_text(name), name, row["note"])
                self.assertEqual(helper.record_name_read(name),
                                 {"when": list(WHEN), "channel": row["part"], "counter": counter}, row["note"])
                self.assertTrue(name.startswith("IPTV ") and name.endswith(".ts"))

    def test_u1_the_time_is_the_local_time_it_is_handed(self):
        local = time.struct_time((2026, 12, 26, 21, 5, 33, 5, 360, 0))
        self.assertEqual(helper.record_file_name(local), STAMP + ".ts")

    def test_u1_a_name_takes_only_a_part_the_rule_made(self):
        for part in ("a/b", "../x", ".hidden", "a.b", " x", "x ", "-x", "a  b", "A" * 81, "x (2)", 5, None):
            with self.assertRaises(ValueError, msg=repr(part)):
                helper.record_file_name(WHEN, part)


# ------------------------------------------------------------------ U2

class NameReaderTest(unittest.TestCase):
    """U2: the reader `recordings list` uses, and its rows (5.4)."""

    def entry(self, name, mtime=100, size=5, uid=1000, kind=stat.S_IFREG):
        return (name, kind | 0o600, uid, size, mtime)

    def test_u2_the_reader(self):
        wrong = [(row.get("note", row["name"]), helper.record_name_read(row["name"]), row["read"])
                 for row in NAMES["reads"] if helper.record_name_read(row["name"]) != row["read"]]
        self.assertEqual(wrong, [])
        self.assertGreaterEqual(len([row for row in NAMES["reads"] if row["read"] is None]), 15)

    def test_u2_the_reader_reads_only_what_the_rule_writes(self):
        # Every name the reader takes is one the maker gives back unchanged.
        for row in NAMES["reads"]:
            read = helper.record_name_read(row["name"])
            if read is not None:
                self.assertEqual(helper.record_file_name(read["when"], read["channel"], read["counter"]), row["name"])

    def test_u2_rows_are_this_accounts_regular_files_that_fit(self):
        a, b, c = STAMP + " A.ts", STAMP + " B.ts", "IPTV 2026-12-27 08.00.00.ts"
        entries = [
            self.entry(a, mtime=100.9, size=7),
            self.entry(b, mtime=300),
            self.entry(c, mtime=200),
            self.entry("notes.txt"),
            self.entry(STAMP + " other.ts", uid=1001),
            self.entry(STAMP + " link.ts", kind=stat.S_IFLNK),
            self.entry(STAMP + " folder.ts", kind=stat.S_IFDIR),
        ]
        rows, more, other = helper.record_list_rows(entries, 1000, None, 500)
        self.assertEqual(rows, [
            {"name": b, "bytes": 5, "mtime": 300, "live": False},
            {"name": c, "bytes": 5, "mtime": 200, "live": False},
            {"name": a, "bytes": 7, "mtime": 100, "live": False},
        ])
        self.assertEqual((more, other), (0, 4))

    def test_u2_the_newest_rows_are_kept_and_the_rest_counted(self):
        names = ["IPTV 2026-12-26 21.05.%02d.ts" % second for second in range(60)]
        entries = [self.entry(name, mtime=1000 + index) for index, name in enumerate(names)]
        rows, more, other = helper.record_list_rows(entries + [self.entry("x")], 1000, None, 7)
        self.assertEqual([row["name"] for row in rows], list(reversed(names))[:7])
        self.assertEqual((more, other), (53, 1))
        self.assertEqual(helper.RECORD_LIST_ROWS, 500)
        many = [self.entry("IPTV %04d-01-01 00.00.00.ts" % year, mtime=year) for year in range(1000, 1600)]
        rows, more, other = helper.record_list_rows(many, 1000, None, helper.RECORD_LIST_ROWS)
        self.assertEqual((len(rows), more, other), (500, 100, 0))
        self.assertEqual(rows[0]["mtime"], 1599)

    def test_u2_equal_times_are_ordered_by_name(self):
        a, b = STAMP + " A.ts", STAMP + " B.ts"
        rows, _, _ = helper.record_list_rows([self.entry(a), self.entry(b)], 1000, None, 500)
        self.assertEqual([row["name"] for row in rows], [b, a])

    def test_u2_the_live_mark_is_the_file_the_record_names(self):
        a, b = STAMP + " A.ts", STAMP + " B.ts"
        rows, _, _ = helper.record_list_rows([self.entry(a), self.entry(b)], 1000, a, 500)
        self.assertEqual({row["name"]: row["live"] for row in rows}, {a: True, b: False})


# ------------------------------------------------------------------ U3

ME, OTHER = 1000, 1001
HOME = "/home/u"
ROOTS = ["/home/u/.cache/omarchy-iptv", "/home/u/.local/state/omarchy-iptv", "/run/user/1000/omarchy-iptv",
         "/home/u/.config/omarchy/plugins/io.example.iptv"]
LOCAL_TYPES = ("ext4", "ext3", "ext2", "btrfs", "xfs", "f2fs", "zfs", "bcachefs")


def mount(ident, parent, point, kind, optional=("shared:1",)):
    """One line of /proc/self/mountinfo."""
    return " ".join([str(ident), str(parent), "8:%d" % ident, "/", point, "rw,relatime"] + list(optional)
                    + ["-", kind, "/dev/x%d" % ident, "rw"])


def table(*rows):
    return "\n".join(mount(*row) for row in rows) + "\n"


LOCAL = table((1, 0, "/", "ext4"))


class FakeFs:
    """The filesystem the folder rules are handed: a tree of lstat results
    and link targets, and a mount table. Stricter than the kernel in one
    way: its lstat follows no link in the middle of a path, which the walk
    never needs because it resolves every component itself."""

    def __init__(self, mounts=LOCAL):
        self.nodes, self.links, self.table, self.calls = {}, {}, mounts, []
        self.folder("/", uid=0).folder("/home", uid=0).folder(HOME, mode=0o700).folder(HOME + "/Videos")

    def add(self, path, kind, uid, mode, dev):
        self.nodes[path] = types.SimpleNamespace(st_mode=kind | mode, st_uid=uid, st_dev=dev)
        return self

    def folder(self, path, uid=ME, mode=0o755, dev=1):
        return self.add(path, stat.S_IFDIR, uid, mode, dev)

    def file(self, path, uid=ME, mode=0o644, dev=1):
        return self.add(path, stat.S_IFREG, uid, mode, dev)

    def link(self, path, target, uid=ME):
        self.links[path] = target
        return self.add(path, stat.S_IFLNK, uid, 0o777, 1)

    def gone(self, path):
        del self.nodes[path]
        return self

    def lstat(self, path):
        self.calls.append(path)
        if path not in self.nodes:
            raise FileNotFoundError(path)
        return self.nodes[path]

    def readlink(self, path):
        return self.links[path]

    def mounts(self):
        return self.table


class FolderRulesTest(unittest.TestCase):
    """U3: the folder rules (5.1), each handed everything it judges."""

    def facts(self, fs, setting=None):
        return helper.record_folder_facts(setting, HOME, ME, ROOTS, fs)

    def rule(self, fs, setting=None):
        with self.assertRaises(helper.RecordFolderRefused) as caught:
            self.facts(fs, setting)
        return caught.exception.rule

    def test_u3_the_default_base_on_a_local_disk(self):
        self.assertEqual(self.facts(FakeFs()), {
            "base": "/home/u/Videos", "path": "/home/u/Videos/omarchy-iptv", "shown": "~/Videos/omarchy-iptv",
            "device": 1, "baseExists": True, "exists": False})
        for setting in ("", None, 5, [], {"a": 1}):
            self.assertEqual(self.facts(FakeFs(), setting)["base"], "/home/u/Videos", repr(setting))

    def test_u3_the_filesystem_allowlist(self):
        self.assertEqual(helper.RECORD_FILESYSTEMS, frozenset(LOCAL_TYPES))
        for kind in LOCAL_TYPES:
            self.assertEqual(self.facts(FakeFs(table((1, 0, "/", kind))))["base"], "/home/u/Videos", kind)
        for kind in ("tmpfs", "nfs", "nfs4", "cifs", "smb3", "fuse.sshfs", "fuse", "fuseblk", "vfat", "exfat",
                     "overlay", "9p", "ntfs3", "ramfs", "ecryptfs", "EXT4", "ext", "ext44", "btrfs2"):
            self.assertEqual(self.rule(FakeFs(table((1, 0, "/", kind)))), "filesystem", kind)
        refused = helper.RecordFolderRefused("filesystem")
        self.assertEqual(refused.code, "folder_unusable")

    def test_u3_the_mount_that_holds_the_base_is_the_longest_prefix(self):
        nfs_home = table((1, 0, "/", "ext4"), (2, 1, "/home", "nfs"))
        self.assertEqual(self.rule(FakeFs(nfs_home)), "filesystem")
        disk_home = table((1, 0, "/", "tmpfs"), (2, 1, "/home", "btrfs"))
        self.assertEqual(self.facts(FakeFs(disk_home))["base"], "/home/u/Videos")
        # A prefix is whole components: /home/u/Vid holds nothing of /home/u/Videos.
        beside = table((1, 0, "/", "ext4"), (2, 1, "/home/u/Vid", "nfs"), (3, 1, "/home/u/Videos2", "nfs"))
        self.assertEqual(self.facts(FakeFs(beside))["base"], "/home/u/Videos")
        on_it = table((1, 0, "/", "ext4"), (2, 1, "/home/u/Videos", "nfs"))
        self.assertEqual(self.rule(FakeFs(on_it)), "filesystem")
        deeper = table((1, 0, "/", "nfs"), (2, 1, "/home", "nfs"), (3, 2, "/home/u", "xfs"))
        self.assertEqual(self.facts(FakeFs(deeper))["base"], "/home/u/Videos")
        # No optional field, and two of them: the type is the field after the dash.
        bare = mount(1, 0, "/", "tmpfs", optional=()) + "\n" + mount(2, 1, "/home", "ext4", optional=("shared:2", "master:1")) + "\n"
        self.assertEqual(self.facts(FakeFs(bare))["base"], "/home/u/Videos")
        # The real path is what is placed, not the text typed.
        linked = FakeFs(table((1, 0, "/", "ext4"), (2, 1, "/mnt/share", "cifs")))
        linked.folder("/mnt", uid=0).folder("/mnt/share", uid=0).folder("/mnt/share/tv").link("/home/u/tv", "/mnt/share/tv")
        self.assertEqual(self.rule(linked, "/home/u/tv"), "filesystem")

    def test_u3_a_mount_hidden_under_another_is_not_the_one_that_holds_the_base(self):
        # A disk mounted at /home/u, then a memory-backed mount put over /home:
        # the longest prefix names the disk, which the path no longer reaches.
        hidden = table((1, 0, "/", "ext4"), (3, 1, "/home/u", "ext4"), (2, 1, "/home", "tmpfs"))
        self.assertEqual(self.rule(FakeFs(hidden)), "filesystem")
        # Two mounts on one point: the upper one holds the folder, in either order of lines.
        over = table((1, 0, "/", "ext4"), (2, 1, "/home", "ext4"), (3, 2, "/home", "tmpfs"))
        self.assertEqual(self.rule(FakeFs(over)), "filesystem")
        turned = table((1, 0, "/", "ext4"), (3, 2, "/home", "tmpfs"), (2, 1, "/home", "ext4"))
        self.assertEqual(self.rule(FakeFs(turned)), "filesystem")
        under = table((1, 0, "/", "ext4"), (2, 1, "/home", "tmpfs"), (3, 2, "/home", "ext4"))
        self.assertEqual(self.facts(FakeFs(under))["base"], "/home/u/Videos")

    def test_u3_a_mount_table_that_cannot_be_read_places_no_folder(self):
        good = mount(1, 0, "/", "ext4")
        for text in (None, "", "garbage", good + "\nnot a line of the table\n", mount(2, 1, "/home", "ext4") + "\n",
                     "1 0 8:1 / / rw - \n", "x 0 8:1 / / rw - ext4 /dev/x rw\n", "1 0 8:1 / / rw ext4 /dev/x rw\n",
                     good + "\n" + good + "\n", 5):
            self.assertEqual(self.rule(FakeFs(text)), "filesystem", repr(text))

    def test_u3_a_mount_point_is_read_with_its_escapes(self):
        escaped = "/home/u/My" + chr(92) + "040Videos"
        fs = FakeFs(table((1, 0, "/", "ext4"), (2, 1, escaped, "nfs")))
        fs.folder("/home/u/My Videos")
        self.assertEqual(self.rule(fs, "/home/u/My Videos"), "filesystem")
        self.assertEqual(helper.record_parse_mounts(table((7, 3, escaped, "nfs"))), [(7, 3, "/home/u/My Videos", "nfs")])

    def test_u3_the_real_table_is_read_whole_or_not_at_all(self):
        fs = helper.record_real_fs()
        rows = helper.record_parse_mounts(fs.mounts())
        self.assertTrue(rows and any(row[2] == "/" for row in rows))
        with mock.patch.object(helper, "RECORD_MOUNTS_BYTES", 16):
            self.assertIsNone(fs.mounts())

    def test_u3_the_ancestor_rule(self):
        self.assertEqual(self.rule(FakeFs().folder("/home", uid=OTHER)), "ancestor")
        self.assertEqual(self.rule(FakeFs().folder(HOME, mode=0o770)), "ancestor")
        self.assertEqual(self.rule(FakeFs().folder(HOME, mode=0o757)), "ancestor")
        self.assertEqual(self.rule(FakeFs().folder(HOME + "/Videos", mode=0o775)), "ancestor")
        self.assertEqual(self.rule(FakeFs().folder(HOME + "/Videos", uid=OTHER)), "ancestor")
        self.assertEqual(self.rule(FakeFs().folder("/", uid=OTHER)), "ancestor")
        self.assertEqual(self.rule(FakeFs().folder("/home", uid=OTHER, mode=0o1777)), "ancestor")
        self.assertEqual(helper.RecordFolderRefused("ancestor").code, "folder_unusable")
        # Sticky and writable, as /tmp is; root's own folder; a private one.
        self.assertTrue(self.facts(FakeFs().folder("/", uid=0, mode=0o1777)))
        self.assertTrue(self.facts(FakeFs().folder("/home", uid=0, mode=0o1777)))
        self.assertTrue(self.facts(FakeFs().folder(HOME + "/Videos", uid=0)))
        self.assertTrue(self.facts(FakeFs().folder(HOME + "/Videos", mode=0o700)))
        # The folders judged are the REAL path's: a writable folder the link
        # leads through is refused, though the typed path never names it.
        fs = FakeFs().folder("/srv", uid=0).folder("/srv/open", uid=0, mode=0o777).folder("/srv/open/tv")
        fs.link("/home/u/tv", "/srv/open/tv")
        self.assertEqual(self.rule(fs, "/home/u/tv"), "ancestor")

    def test_u3_a_base_through_another_owners_link_is_refused(self):
        def tree(owner):
            return FakeFs().folder(HOME + "/disk").link(HOME + "/tv", "/home/u/disk", uid=owner)
        self.assertEqual(self.rule(tree(OTHER), "/home/u/tv"), "link")
        self.assertEqual(helper.RecordFolderRefused("link").code, "folder_unusable")
        mine = self.facts(tree(ME), "/home/u/tv")
        self.assertEqual((mine["base"], mine["path"], mine["shown"]),
                         ("/home/u/disk", "/home/u/disk/omarchy-iptv", "~/tv/omarchy-iptv"))
        self.assertEqual(self.facts(tree(0), "~/tv")["base"], "/home/u/disk")
        # In the middle of the path, in a link's own target, and for the default base.
        middle = FakeFs().folder("/data", uid=0).folder("/data/u").folder("/data/u/tv").link(HOME + "/d", "/data/u", uid=OTHER)
        self.assertEqual(self.rule(middle, "/home/u/d/tv"), "link")
        chain = FakeFs().folder(HOME + "/disk").link(HOME + "/b", "disk", uid=OTHER).link(HOME + "/a", "b")
        self.assertEqual(self.rule(chain, "/home/u/a"), "link")
        chain.link(HOME + "/b", "disk", uid=ME)
        self.assertEqual(self.facts(chain, "/home/u/a")["base"], "/home/u/disk")
        default = FakeFs().gone(HOME + "/Videos").folder(HOME + "/disk").link(HOME + "/Videos", "disk", uid=OTHER)
        self.assertEqual(self.rule(default), "link")
        loop = FakeFs().link(HOME + "/x", "y").link(HOME + "/y", "x")
        self.assertEqual(self.rule(loop, "/home/u/x"), "missing")
        up = FakeFs().folder(HOME + "/disk")
        self.assertEqual(self.facts(up, "/home/u/Videos/../disk/./")["base"], "/home/u/disk")

    def test_u3_the_real_path_is_taken_once(self):
        # One pass gives the real path AND the facts the ancestor rule
        # judges: nothing is looked at a second time for something to have
        # changed under.
        fs = FakeFs()
        self.facts(fs)
        self.assertEqual(fs.calls, ["/", "/home", "/home/u", "/home/u/Videos", "/home/u/Videos/omarchy-iptv"])
        linked = FakeFs().folder(HOME + "/disk").link(HOME + "/tv", "/home/u/disk")
        self.facts(linked, "/home/u/tv")
        self.assertEqual(linked.calls, ["/", "/home", "/home/u", "/home/u/tv", "/home", "/home/u", "/home/u/disk",
                                        "/home/u/disk/omarchy-iptv"])

    def test_u3_the_base_text(self):
        for setting in ("Videos", "./Videos", "~u/Videos", "~", "~Videos", "$HOME/Videos", "/home/u/" + "v" * 1024,
                        "~/" + "v" * 1023, "/home/u/Vid" + chr(10) + "eos", "/home/u/Vid" + chr(0x9b) + "eos",
                        "/home/u/Vid" + chr(0x7f), "/home/u/" + chr(0xD800)):
            self.assertEqual(self.rule(FakeFs(), setting), "form", ascii(setting))
        self.assertEqual(helper.RecordFolderRefused("form").code, "no_folder")
        self.assertEqual(helper.RECORD_DIR_BYTES, 1024)
        # At the bound the text is read, and then the folder is looked for.
        self.assertEqual(self.rule(FakeFs(), "/" + "v" * 1023), "missing")
        self.assertEqual(self.facts(FakeFs(), "~/Videos")["base"], "/home/u/Videos")
        self.assertEqual(self.facts(FakeFs(), "~/Videos///")["shown"], "~/Videos/omarchy-iptv")
        # The expanded text is measured too; a home that is no path expands nothing.
        with self.assertRaises(helper.RecordFolderRefused) as caught:
            helper.record_folder_facts("~/Videos", "", ME, ROOTS, FakeFs())
        self.assertEqual(caught.exception.rule, "form")

    def test_u3_only_the_default_base_may_be_missing(self):
        self.assertEqual(self.rule(FakeFs(), "/home/u/Recordings"), "missing")
        self.assertEqual(helper.RecordFolderRefused("missing").code, "no_folder")
        self.assertEqual(self.rule(FakeFs().gone(HOME + "/Videos"), "/home/u/Videos"), "missing")
        self.assertEqual(self.rule(FakeFs().gone(HOME + "/Videos"), "~/Videos"), "missing")
        absent = self.facts(FakeFs().gone(HOME + "/Videos"))
        self.assertEqual(absent, {"base": "/home/u/Videos", "path": "/home/u/Videos/omarchy-iptv",
                                  "shown": "~/Videos/omarchy-iptv", "device": 1, "baseExists": False, "exists": False})
        # The rules are then asked of the folder it would be made in.
        self.assertEqual(self.rule(FakeFs().gone(HOME + "/Videos").folder(HOME, mode=0o777)), "ancestor")
        self.assertEqual(self.rule(FakeFs(table((1, 0, "/", "tmpfs"))).gone(HOME + "/Videos")), "filesystem")
        self.assertEqual(self.rule(FakeFs().gone(HOME + "/Videos").gone(HOME)), "missing")
        # Something there that is no folder is not a folder to make.
        self.assertEqual(self.rule(FakeFs().file(HOME + "/Videos")), "not_folder")
        self.assertEqual(self.rule(FakeFs().file(HOME + "/tv"), "/home/u/tv"), "not_folder")
        self.assertEqual(helper.RecordFolderRefused("not_folder").code, "no_folder")
        self.assertEqual(self.rule(FakeFs().gone(HOME + "/Videos").link(HOME + "/Videos", "nowhere")), "missing")
        self.assertEqual(self.rule(FakeFs().file(HOME + "/f"), "/home/u/f/tv"), "missing")

    def test_u3_a_base_inside_the_plugins_own_folders_is_refused(self):
        for root in ROOTS:
            fs = FakeFs()
            at = ""
            for piece in (root + "/deep/er").split("/")[1:]:
                at += "/" + piece
                if at not in fs.nodes:
                    fs.folder(at)
            parent = root.rpartition("/")[0]
            self.assertEqual(self.rule(fs, root), "inside", root)
            self.assertEqual(self.rule(fs, root + "/deep/er"), "inside", root)
            fs.link(HOME + "/in", root + "/deep")
            self.assertEqual(self.rule(fs, "/home/u/in"), "inside", root)
            # A folder beside it, named alike, is not inside it.
            fs.folder(root + "-old")
            self.assertEqual(self.facts(fs, root + "-old")["base"], root + "-old")
            if root.endswith("/omarchy-iptv"):
                # Its parent would make the plugin's own folder the recordings folder.
                self.assertEqual(self.rule(fs, parent), "inside", parent)
        self.assertEqual(helper.RecordFolderRefused("inside").code, "folder_unusable")

    def test_u3_the_subfolder(self):
        folder = HOME + "/Videos/omarchy-iptv"
        self.assertTrue(self.facts(FakeFs().folder(folder, mode=0o700))["exists"])
        self.assertEqual(self.rule(FakeFs().folder(HOME + "/elsewhere").link(folder, "/home/u/elsewhere")), "subfolder")
        self.assertEqual(self.rule(FakeFs().folder(folder, uid=OTHER)), "subfolder")
        self.assertEqual(self.rule(FakeFs().folder(folder, uid=0)), "subfolder")
        self.assertEqual(self.rule(FakeFs().folder(folder, dev=2)), "subfolder")
        self.assertEqual(self.rule(FakeFs().file(folder)), "subfolder")
        self.assertEqual(helper.RecordFolderRefused("subfolder").code, "folder_unusable")

    def test_u3_a_refusal_carries_a_rule_and_no_path(self):
        self.assertEqual(sorted(set(code for code, _ in helper.RECORD_FOLDER_RULES.values())),
                         ["folder_unusable", "no_folder"])
        for rule, (code, why) in helper.RECORD_FOLDER_RULES.items():
            refused = helper.RecordFolderRefused(rule)
            self.assertEqual((refused.rule, refused.code, refused.why, str(refused)), (rule, code, why, rule))
            self.assertTrue(helper.record_refusal_sentence(code))
            self.assertNotIn("/", why.replace("~/", ""))
        fs = FakeFs()
        with self.assertRaises(helper.RecordFolderRefused) as caught:
            self.facts(fs, "/home/u/qqqqqq/zzzzzz")
        told = "%s %r %s" % (caught.exception, caught.exception.args, caught.exception.why)
        self.assertEqual([word for word in SECRETS if word in told], [])

    def test_u3_the_free_space_floor(self):
        self.assertEqual(helper.RECORD_MIN_FREE_BYTES, AMOUNTS["defaults"]["minFreeBytes"])
        for row in AMOUNTS["startSpace"]:
            self.assertEqual(helper.record_start_space_refused(row["free"], row["floor"], row["forward"]),
                             row["refused"], row)
        for row in AMOUNTS["runningSpace"]:
            self.assertEqual(helper.record_space_low(row["free"], row["floor"]), row["low"], row)
        # What an account without privilege can use, not what root can.
        found = types.SimpleNamespace(f_bavail=10, f_bfree=99, f_frsize=4096, f_bsize=1024)
        self.assertEqual(helper.record_free_bytes(found), 40960)


def acl_text(entries):
    """A POSIX access control list as the kernel's xattr holds it."""
    out = struct.pack("<I", 2)
    for tag, perm, ident in entries:
        out += struct.pack("<HHI", tag, perm, ident)
    return out


ACL_USER_OBJ, ACL_USER, ACL_GROUP_OBJ, ACL_MASK, ACL_OTHER, ACL_NO_ID = 0x01, 0x02, 0x04, 0x10, 0x20, 0xFFFFFFFF
GRANTING = [(ACL_USER_OBJ, 7, ACL_NO_ID), (ACL_USER, 7, 65534), (ACL_GROUP_OBJ, 7, ACL_NO_ID),
            (ACL_MASK, 7, ACL_NO_ID), (ACL_OTHER, 7, ACL_NO_ID)]
# One named account may write, and nobody else: the owner's group and others have nothing.
NAMED = [(ACL_USER_OBJ, 7, ACL_NO_ID), (ACL_USER, 7, 65534), (ACL_GROUP_OBJ, 0, ACL_NO_ID),
         (ACL_MASK, 7, ACL_NO_ID), (ACL_OTHER, 0, ACL_NO_ID)]


class FolderAclTest(unittest.TestCase):
    """U3: a default access control list on the base (5.1, the critic's
    row). Asked of the kernel, on a real folder."""

    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="rec-acl-")
        self.addCleanup(shutil.rmtree, self.work, True)
        self.base = os.path.join(self.work, "base")
        os.mkdir(self.base, 0o700)
        self.folder = os.path.join(self.base, "omarchy-iptv")
        self.device = os.lstat(self.base).st_dev

    def grant(self, name, entries=GRANTING):
        try:
            os.setxattr(self.base, name, acl_text(entries))
        except OSError as error:
            self.skipTest("no access control lists in this folder: %s" % error.strerror)

    def bits(self, path):
        return stat.S_IMODE(os.lstat(path).st_mode) & 0o077

    def test_u3_a_default_acl_on_the_base_grants_nothing_in_the_folder_made(self):
        self.grant("system.posix_acl_default")
        # The control: a folder made the ordinary way inherits the grant.
        os.mkdir(os.path.join(self.base, "plain"))
        self.assertNotEqual(self.bits(os.path.join(self.base, "plain")), 0)
        # mkdir(0700) alone, with the second layer held off: the list's mask is empty.
        with mock.patch.object(helper.os, "fchmod") as second:
            os.close(helper.record_open_subfolder(self.folder, os.getuid(), self.device, create=True))
        self.assertEqual(self.bits(self.folder), 0)
        self.assertEqual(second.call_count, 0)

    def test_u3_a_folder_found_with_a_grant_loses_it_at_a_start(self):
        self.grant("system.posix_acl_default")
        os.mkdir(self.folder, 0o700)
        os.chmod(self.folder, 0o775)
        self.assertNotEqual(self.bits(self.folder), 0)
        # A read changes no mode.
        os.close(helper.record_open_subfolder(self.folder, os.getuid(), self.device))
        self.assertEqual(self.bits(self.folder), 0o075)
        os.close(helper.record_open_subfolder(self.folder, os.getuid(), self.device, create=True))
        self.assertEqual(self.bits(self.folder), 0)

    def test_u3_an_acl_that_grants_write_on_the_way_shows_in_the_bits_the_rule_reads(self):
        self.assertFalse(helper.record_ancestors_refused([os.lstat(self.base)], os.getuid()))
        # The list's mask is what the mode's group bits hold, so a grant to
        # a named account is seen though the group itself is given nothing.
        self.grant("system.posix_acl_access", NAMED)
        self.assertEqual(stat.S_IMODE(os.lstat(self.base).st_mode), 0o770)
        self.assertTrue(helper.record_ancestors_refused([os.lstat(self.base)], os.getuid()))

    def test_u3_a_link_at_the_folders_name_is_not_opened(self):
        elsewhere = os.path.join(self.work, "elsewhere")
        os.mkdir(elsewhere)
        os.symlink(elsewhere, self.folder)
        for create in (False, True):
            with self.assertRaises(helper.RecordFolderRefused) as caught:
                helper.record_open_subfolder(self.folder, os.getuid(), self.device, create=create)
            self.assertEqual(caught.exception.rule, "subfolder")
        self.assertEqual(os.listdir(elsewhere), [])

    def test_u3_a_folder_on_another_device_or_missing_is_refused(self):
        with self.assertRaises(helper.RecordFolderRefused):
            helper.record_open_subfolder(self.folder, os.getuid(), self.device)
        self.assertFalse(os.path.lexists(self.folder))
        os.mkdir(self.folder, 0o700)
        with self.assertRaises(helper.RecordFolderRefused):
            helper.record_open_subfolder(self.folder, os.getuid(), self.device + 1)
        with self.assertRaises(helper.RecordFolderRefused):
            helper.record_open_subfolder(self.folder, os.getuid() + 1, self.device)


# ----------------------------------------------------- the verbs: U2, U10, U12, U13

class VerbFs(helper.RecordFs):
    """The real filesystem under the verbs, with two things canned: the
    mount table, because a test's own folders are memory-backed and the
    real table would refuse them all; and the folders ABOVE the test's own,
    shown as root's, so that the suite does not depend on the modes of the
    temporary folder it is run in. Everything at and below the test's own
    folders is the kernel's answer."""

    def __init__(self, own):
        self.own = [os.path.realpath(path) for path in own]

    def lstat(self, path):
        if any(root.startswith(path.rstrip("/") + "/") for root in self.own):
            return types.SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_uid=0, st_dev=os.lstat(path).st_dev)
        return os.lstat(path)

    def mounts(self):
        return LOCAL


class RecordingsVerbTest(unittest.TestCase):
    def setUp(self):
        self.work = pathlib.Path(os.path.realpath(tempfile.mkdtemp(prefix="rec-verb-")))
        self.addCleanup(shutil.rmtree, str(self.work), True)
        self.home = pathlib.Path(os.path.realpath(helper.home_dir()))
        self.base = self.work / "base"
        self.base.mkdir(mode=0o700)
        self.folder = self.base / "omarchy-iptv"
        fs = VerbFs([str(self.work), str(self.home)])
        patch = mock.patch.object(helper, "record_real_fs", lambda: fs)
        patch.start()
        self.addCleanup(patch.stop)

    def keys(self, value):
        if isinstance(value, dict):
            return set(value) | set().union(*[self.keys(item) for item in value.values()]) if value else set()
        if isinstance(value, list):
            return set().union(*[self.keys(item) for item in value]) if value else set()
        return set()

    def recording(self, name, data=b"12345", mtime=1000):
        path = self.folder / name
        path.write_bytes(data)
        os.utime(str(path), (mtime, mtime))
        return path

    # -- recordings dir

    def test_u10_dir_answers_the_folder_as_shown(self):
        code, reply, out, err = run("recordings", "dir", "--record-dir", str(self.base))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(reply, {"ok": True, "kind": "recordings.dir", "folder": str(self.folder), "exists": False})
        self.folder.mkdir(mode=0o700)
        self.assertEqual(run("recordings", "dir", "--record-dir", str(self.base))[1]["exists"], True)

    def test_u10_home_is_written_as_a_tilde(self):
        mine = self.home / "rec-verb-videos"
        mine.mkdir(mode=0o700)
        self.addCleanup(shutil.rmtree, str(mine), True)
        for typed in ("~/rec-verb-videos", str(mine)):
            code, reply, _, _ = run("recordings", "dir", "--record-dir", typed)
            self.assertEqual((code, reply["folder"]), (0, "~/rec-verb-videos/omarchy-iptv"), typed)

    def test_u10_the_default_base_is_answered_and_never_made(self):
        videos = self.home / "Videos"
        self.assertFalse(videos.exists())
        for verb in ("dir", "list"):
            code, reply, _, err = run("recordings", verb)
            self.assertEqual((code, reply["ok"], reply["folder"], err), (0, True, "~/Videos/omarchy-iptv", ""), verb)
        self.assertEqual(run("recordings", "list")[1],
                         {"ok": True, "kind": "recordings.list", "folder": "~/Videos/omarchy-iptv",
                          "recordings": [], "more": 0, "other": 0})
        self.assertFalse(videos.exists())

    def test_u10_the_read_verbs_make_nothing_and_change_no_mode(self):
        os.chmod(str(self.base), 0o755)
        for verb in ("dir", "list"):
            self.assertEqual(run("recordings", verb, "--record-dir", str(self.base))[0], 0)
        self.assertEqual(os.listdir(str(self.base)), [])
        self.assertEqual(stat.S_IMODE(os.lstat(str(self.base)).st_mode), 0o755)
        self.folder.mkdir(mode=0o755)
        os.chmod(str(self.folder), 0o755)
        for verb in ("dir", "list"):
            self.assertEqual(run("recordings", verb, "--record-dir", str(self.base))[0], 0)
        self.assertEqual(stat.S_IMODE(os.lstat(str(self.folder)).st_mode), 0o755)
        self.assertEqual(os.listdir(str(self.folder)), [])

    # -- recordings list

    def test_u2_the_scan_follows_no_link(self):
        self.folder.mkdir(mode=0o700)
        kept = self.recording(STAMP + " BBC One HD.ts")
        outside = self.work / "outside.ts"
        outside.write_bytes(b"x" * 99)
        os.symlink(str(outside), str(self.folder / "IPTV 2026-12-26 21.05.34.ts"))
        (self.folder / "IPTV 2026-12-26 21.05.35.ts").mkdir()
        (self.folder / "notes.txt").write_text("x")
        code, reply, _, err = run("recordings", "list", "--record-dir", str(self.base))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(reply, {"ok": True, "kind": "recordings.list", "folder": str(self.folder),
                                 "recordings": [{"name": kept.name, "bytes": 5, "mtime": 1000, "live": False}],
                                 "more": 0, "other": 3})
        entries = helper.record_scan(str(self.folder), os.getuid(), os.lstat(str(self.base)).st_dev)
        kinds = dict((name, stat.S_IFMT(mode)) for name, mode, _, _, _ in entries)
        self.assertEqual(kinds["IPTV 2026-12-26 21.05.34.ts"], stat.S_IFLNK)
        self.assertEqual(sorted(size for name, _, _, size, _ in entries if name == kept.name), [5])

    def test_u2_a_linked_folder_is_not_scanned(self):
        elsewhere = self.work / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / (STAMP + ".ts")).write_bytes(b"x")
        os.symlink(str(elsewhere), str(self.folder))
        code, reply, out, err = run("recordings", "list", "--record-dir", str(self.base))
        self.assertEqual((code, reply["ok"], reply["rule"], reply["error"]["code"]), (1, False, "subfolder", "folder_unusable"))
        self.assertNotIn("recordings", reply)
        with self.assertRaises(helper.RecordFolderRefused) as caught:
            helper.record_scan(str(self.folder), os.getuid(), os.lstat(str(self.base)).st_dev)
        self.assertEqual(caught.exception.rule, "subfolder")

    def test_u2_the_list_is_newest_first(self):
        self.folder.mkdir(mode=0o700)
        old = self.recording("IPTV 2026-12-25 08.00.00 One.ts", mtime=1000)
        new = self.recording("IPTV 2026-12-26 08.00.00 Two (2).ts", b"1234567", mtime=3000)
        mid = self.recording("IPTV 2026-12-26 07.00.00.ts", b"", mtime=2000)
        reply = run("recordings", "list", "--record-dir", str(self.base))[1]
        self.assertEqual([(row["name"], row["bytes"], row["mtime"]) for row in reply["recordings"]],
                         [(new.name, 7, 3000), (mid.name, 0, 2000), (old.name, 5, 1000)])

    def test_u10_no_reply_carries_an_id_and_the_fields_are_these(self):
        self.folder.mkdir(mode=0o700)
        self.recording(STAMP + " BBC One HD.ts")
        replies = [run("recordings", "list", "--record-dir", str(self.base))[1],
                   run("recordings", "dir", "--record-dir", str(self.base))[1],
                   run("recordings", "dir", "--record-dir", str(self.work / "absent"))[1],
                   run("recordings", "list", "--record-dir", "relative")[1]]
        self.assertEqual(self.keys(replies[0]), {"ok", "kind", "folder", "recordings", "more", "other",
                                                 "name", "bytes", "mtime", "live"})
        self.assertEqual(self.keys(replies[1]), {"ok", "kind", "folder", "exists"})
        for reply in replies[2:]:
            self.assertEqual(self.keys(reply), {"ok", "kind", "rule", "why", "error", "code", "message"})
        for reply in replies:
            self.assertEqual([key for key in self.keys(reply) if key.lower().endswith("id")], [])
        self.assertEqual([kind for kind in helper.REPLY_KEPT if "record" in kind], [])

    def test_u10_the_reply_fields_are_read_through_their_readings(self):
        for row in (("folder", "text"), ("file", "text"), ("recordings[].name", "text")):
            self.assertIn(row, helper.REPLY_READINGS)
        poisoned = "IPTV 2026-12-26 21.05.33 News " + LOGIN + ".ts"
        payloads = [{"ok": True, "kind": "recordings.dir", "folder": "~/" + LOGIN + "/omarchy-iptv", "exists": True},
                    {"ok": True, "kind": "player.record.status", "file": poisoned},
                    {"ok": True, "kind": "recordings.list", "folder": "~/Videos/omarchy-iptv",
                     "recordings": [{"name": poisoned, "bytes": 1, "mtime": 2, "live": False}], "more": 0, "other": 0}]
        for payload in payloads:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                helper.emit(payload)
            self.assertEqual([word for word in SECRETS if word in out.getvalue()], [], payload["kind"])
            self.assertIn("cdn.test", out.getvalue())

    # -- U12

    def test_u12_a_usage_error_names_options_and_never_values(self):
        cases = [
            (["recordings"], None),
            (["recordings", "zzzzzz"], None),
            (["recordings", "dir", "--record-dir"], "--record-dir"),
            (["recordings", "list", "--socket"], "--socket"),
            (["recordings", "dir", "--record-dir", "/qqqqqq/a", "--zzzzzz=qqqqqq"], None),
            (["recordings", "dir", "--record-dir=/qqqqqq/a", "zzzzzz"], None),
            (["recordings", "list", "/qqqqqq/zzzzzz"], None),
            (["recordings", "dir", "--socket", "/qqqqqq/zzzzzz.sock"], None),
            (["recordings", "list", "--record-dir", "/qqqqqq", "--record-dir"], "--record-dir"),
            (["recordings", "dir", "--help=zzzzzz"], None),
            (["recordings", "list", "--record-dir", "/qqqqqq", "--help=zzzzzz"], None),
        ]
        for args, named in cases:
            code, reply, out, err = run(*args)
            self.assertEqual((code, out), (2, ""), args)
            self.assertEqual([word for word in SECRETS if word in err], [], args)
            self.assertIn("error", err, args)
            if named:
                self.assertIn(named, err, args)

    def test_u12_a_refusal_says_which_rule_and_echoes_no_path(self):
        mine = self.work / "qqqqqq"
        mine.mkdir()
        (mine / "zzzzzz").write_text("a file, not a folder")
        open_to_all = self.work / "open-qqqqqq"
        open_to_all.mkdir()
        os.chmod(str(open_to_all), 0o777)
        (open_to_all / "zzzzzz").mkdir()
        cases = [
            (str(self.work / "qqqqqq-absent" / "zzzzzz"), "missing", "no_folder"),
            (str(mine / "zzzzzz"), "not_folder", "no_folder"),
            ("qqqqqq/zzzzzz", "form", "no_folder"),
            (str(open_to_all / "zzzzzz"), "ancestor", "folder_unusable"),
        ]
        for verb in ("dir", "list"):
            for typed, rule, word in cases:
                code, reply, out, err = run("recordings", verb, "--record-dir", typed)
                self.assertEqual(code, 1, typed)
                self.assertEqual(reply, {"ok": False, "kind": "recordings." + verb, "rule": rule,
                                         "why": helper.RECORD_FOLDER_RULES[rule][1],
                                         "error": {"code": word, "message": helper.record_refusal_sentence(word)}})
                self.assertEqual([secret for secret in SECRETS if secret in out + err], [], typed)
                self.assertNotIn(str(self.work), out + err)

    # -- U13

    def test_u13_a_base_inside_the_plugins_own_folders_is_refused(self):
        inside = [str(ROOT), str(ROOT / "bin"), str(ROOT / "bin" / "helper")]
        for made in (helper.cache_dir(), helper.state_dir(), helper.runtime_dir()):
            os.makedirs(made, mode=0o700, exist_ok=True)
            inside.append(made)
        inside.append(os.path.dirname(helper.cache_dir()))
        before = sorted(os.listdir(str(ROOT / "bin"))), sorted(os.listdir(str(ROOT)))
        for typed in inside:
            for verb in ("dir", "list"):
                code, reply, _, _ = run("recordings", verb, "--record-dir", typed)
                self.assertEqual((code, reply["rule"], reply["error"]["code"]), (1, "inside", "folder_unusable"), typed)
        self.assertEqual((sorted(os.listdir(str(ROOT / "bin"))), sorted(os.listdir(str(ROOT)))), before)
        self.assertIn(os.path.realpath(str(ROOT)), helper.record_private_roots())


# ------------------------------------------------------------------ U11

class OsdTest(unittest.TestCase):
    """U11: the one line on the picture, a row of the word table and counts."""

    def line(self, row):
        return helper.record_osd_text(row["word"], row["seconds"], row["bytes"],
                                      row.get("maxSeconds", AMOUNTS["defaults"]["maxSeconds"]),
                                      row.get("maxBytes", AMOUNTS["defaults"]["maxBytes"]))

    def lawful(self, text):
        return (isinstance(text, str) and len(text) <= OSD["maxLength"] and "$" not in text
                and all(" " <= ch <= "~" for ch in text))

    def test_u11_the_lines(self):
        wrong = [(row["note"], self.line(row), row["text"]) for row in OSD["cases"] if self.line(row) != row["text"]]
        self.assertEqual(wrong, [])
        self.assertEqual([row["note"] for row in OSD["cases"] if not self.lawful(row["text"])], [])
        self.assertGreaterEqual(len(OSD["cases"]), 35)
        self.assertEqual((OSD["maxLength"], helper.RECORD_OSD_MAX), (80, 80))

    def test_u11_the_bounds_default_to_the_settings_defaults(self):
        self.assertEqual(helper.record_osd_text("limit_time", 14400, 5 * 1024 * 1024),
                         "Recording stopped: 4 hour limit. Saved 240 min, 5 MiB")
        self.assertEqual(helper.record_osd_text("limit_size", 60, 5 * 1024 * 1024),
                         "Recording stopped: 20 GiB limit. Saved 1 min, 5 MiB")
        self.assertEqual(helper.record_osd_text("stopped"), "Nothing was recorded")

    def test_u11_every_line_is_ascii_holds_no_dollar_and_fits(self):
        words = list(helper.RECORD_REASONS) + ["recording", "${path}", "$x", "", None, 5, chr(0xE9), "Recording $"]
        numbers = [0, 1, 59, 60, 725, 86400, 2 ** 40, 10 ** 12, 10 ** 30, 10 ** 80, -1, 1.5, float("inf"), float("nan"),
                   None, True, "${path}", "$", chr(0xE9), [1], {"a": 1}]
        bad = []
        made = set()
        for word in words:
            for seconds in numbers:
                for size in numbers:
                    for bound in (60, 14400, 10 ** 80, "${path}"):
                        text = helper.record_osd_text(word, seconds, size, bound, bound)
                        made.add(text)
                        if not self.lawful(text):
                            bad.append((word, seconds, size, bound, text))
        self.assertEqual(bad[:5], [])
        self.assertIn("", made)
        self.assertGreater(len(made), 200)
        # A word the table does not know gives no line at all: the word is never printed.
        for word in ("${path}", "$x", "", None, 5, chr(0xE9), "Recording $"):
            self.assertEqual(helper.record_osd_text(word, 725, 880803840), "", repr(word))

    def test_u11_the_amounts_are_the_amount_fixtures(self):
        for row in AMOUNTS["sizes"]:
            if isinstance(row["bytes"], int) and not isinstance(row["bytes"], bool) and row["bytes"] > 0:
                self.assertEqual(helper.record_osd_text("stopped", 725, row["bytes"]),
                                 "Recording saved: 12 min, " + row["text"], row)
                self.assertEqual(helper.record_osd_text("no_data", 725, row["bytes"]),
                                 "Recording stopped: no data arrived. Saved 12 min, " + row["text"], row)
        for row in AMOUNTS["minutes"]:
            self.assertEqual(helper.record_osd_text("stopped", row["seconds"], 880803840),
                             "Recording saved: " + row["text"] + ", 840 MiB", row)
        for row in AMOUNTS["limitTime"]:
            self.assertEqual(helper.record_osd_text("limit_time", 725, 880803840, row["seconds"], 0),
                             "Recording stopped: " + row["text"] + " limit. Saved 12 min, 840 MiB", row)
        for row in AMOUNTS["limitSize"]:
            self.assertEqual(helper.record_osd_text("limit_size", 725, 880803840, 0, row["bytes"]),
                             "Recording stopped: " + row["text"] + " limit. Saved 12 min, 840 MiB", row)


# ------------------------------------------------------------------ U19

class AmountsTest(unittest.TestCase):
    """U19: one unit for a size everywhere (J998, J1016), and the clamps."""

    def test_u19_a_size_is_said_in_mib_or_gib(self):
        self.assertEqual(AMOUNTS["units"], {"MiB": 1024 * 1024, "GiB": 1024 * 1024 * 1024})
        self.assertEqual((helper.RECORD_MIB, helper.RECORD_GIB), (AMOUNTS["units"]["MiB"], AMOUNTS["units"]["GiB"]))
        wrong = [(row, helper.record_size_text(row["bytes"])) for row in AMOUNTS["sizes"]
                 if helper.record_size_text(row["bytes"]) != row["text"]]
        self.assertEqual(wrong, [])
        said = set(helper.record_size_text(2 ** power + extra).rpartition(" ")[2]
                   for power in range(0, 60) for extra in (0, 1, 12345))
        self.assertEqual(said, {"MiB", "GiB"})

    def test_u19_minutes_and_the_limit_words(self):
        for row in AMOUNTS["minutes"]:
            self.assertEqual(helper.record_minutes_text(row["seconds"]), row["text"], row)
        for row in AMOUNTS["limitTime"]:
            self.assertEqual(helper.record_limit_time_text(row["seconds"]), row["text"], row)
            self.assertEqual(helper.record_limit_text("limit_time", row["seconds"], 0), row["text"], row)
        for row in AMOUNTS["limitSize"]:
            self.assertEqual(helper.record_limit_text("limit_size", 0, row["bytes"]), row["text"], row)
        self.assertEqual(helper.record_limit_text("stopped", 14400, 1024), "")

    def test_u19_the_setting_is_recordmaxgib_and_the_ranges_are_these(self):
        self.assertEqual(sorted(AMOUNTS["settings"]), ["recordMaxGiB", "recordMaxMinutes"])
        for name, bounds in AMOUNTS["settings"].items():
            self.assertEqual(helper.RECORD_CLAMPS[name], (bounds["min"], bounds["max"], bounds["default"]), name)
        gib, minutes = AMOUNTS["settings"]["recordMaxGiB"], AMOUNTS["settings"]["recordMaxMinutes"]
        self.assertEqual((helper.RECORD_MAX_GIB_MIN, helper.RECORD_MAX_GIB_MAX, helper.RECORD_MAX_GIB_DEFAULT),
                         (gib["min"], gib["max"], gib["default"]))
        self.assertEqual((helper.RECORD_MAX_MINUTES_MIN, helper.RECORD_MAX_MINUTES_MAX,
                          helper.RECORD_MAX_MINUTES_DEFAULT), (minutes["min"], minutes["max"], minutes["default"]))
        # The helper's defaults are the settings' defaults, in its own units.
        self.assertEqual(AMOUNTS["defaults"], {"maxSeconds": minutes["default"] * 60,
                                               "maxBytes": gib["default"] * AMOUNTS["units"]["GiB"],
                                               "minFreeBytes": 2 * AMOUNTS["units"]["GiB"]})
        for name, default in AMOUNTS["defaults"].items():
            self.assertEqual(helper.RECORD_CLAMPS[name][2], default, name)
        # Every value a setting can hold is inside the helper's own clamp.
        self.assertEqual(helper.record_clamp("maxBytes", gib["min"] * helper.RECORD_GIB), helper.RECORD_GIB)
        self.assertEqual(helper.record_clamp("maxBytes", gib["max"] * helper.RECORD_GIB), 1024 * helper.RECORD_GIB)
        self.assertEqual(helper.record_clamp("maxSeconds", minutes["min"] * 60), 60)
        self.assertEqual(helper.record_clamp("maxSeconds", minutes["max"] * 60), 86400)

    def test_u19_the_clamps(self):
        wrong = [(row, helper.record_clamp(row["kind"], row["value"])) for row in AMOUNTS["clamps"]
                 if helper.record_clamp(row["kind"], row["value"]) != row["out"]]
        self.assertEqual(wrong, [])
        self.assertEqual(sorted(set(row["kind"] for row in AMOUNTS["clamps"])), sorted(helper.RECORD_CLAMPS))
        self.assertEqual((helper.RECORD_MAX_BYTES_MIN, helper.RECORD_MAX_BYTES_MAX), (64 * 1024 ** 2, 1024 ** 4))
        self.assertEqual((helper.RECORD_MAX_SECONDS_MIN, helper.RECORD_MAX_SECONDS_MAX), (60, 24 * 3600))


# ------------------------------------------------------------ the words

def document_table(header):
    """The rows of the document's table under `header`, cell by cell."""
    lines = DOCUMENT.read_text(encoding="utf-8").split("\n")
    start = lines.index(header)
    rows = []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def ticked(cell):
    """The words a cell writes between backticks before its first bracket."""
    return cell.split(" (")[0].split("`")[1::2]


class WordsTest(unittest.TestCase):
    """Every reason word, start_failed detail and refusal of the document's
    tables is the fixture's, and the fixture's is the helper's."""

    def limits(self):
        time_text = [row["text"] for row in AMOUNTS["limitTime"] if row["seconds"] == AMOUNTS["defaults"]["maxSeconds"]]
        size_text = [row["text"] for row in AMOUNTS["limitSize"] if row["bytes"] == AMOUNTS["defaults"]["maxBytes"]]
        return {"time": time_text[0], "size": size_text[0]}

    def test_words_the_documents_reasons_are_the_fixtures(self):
        written = {}
        for cells in document_table("| Reason | Who writes it | On the picture | On the card |"):
            picture, card = cells[2], cells[3]
            if picture == "-":
                shape = ("none", None)
            elif picture.startswith("saved (the `Recording saved` line)"):
                shape = ("saved", None)
            else:
                shape = ("phrase", picture)
            if card == "none":
                sentence = None
            elif card.startswith("the sentence of the record's `detail`"):
                sentence = "{detail}"
                self.assertEqual([row["sentence"] for row in WORDS["details"] if row["sentence"] not in card], [])
            else:
                sentence = card
            written[ticked(cells[0])[0]] = shape + (sentence,)
            if "any word a reader does not know" in cells[0]:
                self.assertEqual(ticked(cells[0]), [WORDS["unknownReason"]])
        limits = self.limits()
        expected = {}
        for row in WORDS["reasons"]:
            def fill(text, limit=limits.get(row["limit"])):
                return text if text is None or limit is None else text.replace("{limit}", limit)
            expected[row["word"]] = (row["picture"], fill(row["phrase"]), fill(row["card"]))
        self.assertEqual(written, expected)
        self.assertEqual(len(written), 23)

    def test_words_the_documents_details_are_the_fixtures(self):
        rows = document_table("| `detail` | What happened | Who writes it | The sentence (section 6) |")
        self.assertEqual([(ticked(cells[0])[0], cells[3]) for cells in rows],
                         [(row["detail"], row["sentence"]) for row in WORDS["details"]])
        text = " ".join(DOCUMENT.read_text(encoding="utf-8").split())
        self.assertIn("a detail outside the table reads as `%s`'s sentence" % WORDS["unknownDetail"], text)

    def test_words_the_documents_refusals_are_the_fixtures(self):
        lines = DOCUMENT.read_text(encoding="utf-8").split("\n")
        self.assertEqual(lines[lines.index("**The refusals.**") + 2], "| Word | Sentence |")
        written = []
        for cells in document_table("| Word | Sentence |"):
            words = ticked(cells[0])
            if not words:
                self.assertEqual(cells, ["the slot is busy", "nothing is said"])
                continue
            if words == ["busy"]:
                verbs = [verb for verb, mark in (("stop", "the stop verb"), ("start", "a start or the toggle"),
                                                 ("toggle", "a start or the toggle"), ("ack", "the acknowledge verb"))
                         if mark in cells[0]]
                self.assertTrue(verbs, cells[0])
                written += [("busy", verb, cells[1]) for verb in verbs]
            else:
                written += [(word, None, cells[1]) for word in words]
        expected = [(row["word"], row.get("verb"), row["sentence"]) for row in WORDS["refusals"]]
        self.assertEqual([(word, verb) for word, verb, _ in written], [(word, verb) for word, verb, _ in expected])
        for (word, verb, cell), (_, _, sentence) in zip(written, expected):
            if sentence:
                self.assertTrue(cell == sentence or cell.startswith(sentence + " "), (word, verb, cell))
            else:
                self.assertTrue(cell.startswith("nothing is said"), (word, verb, cell))

    def test_words_the_documents_lines_are_the_fixtures(self):
        text = " ".join(DOCUMENT.read_text(encoding="utf-8").split())
        picture, card = WORDS["picture"], WORDS["card"]

        def filled(template, phrase="<reason>"):
            return template.replace("{minutes}", "12 min").replace("{size}", "840 MiB").replace("{phrase}", phrase)
        for line in (picture["start"], filled(picture["saved"]), picture["nothing"], filled(picture["stopped"]),
                     filled(card["saved"]), card["nothing"], card["gap"], card["unanswered"]):
            self.assertIn("`%s`" % line, text)
        self.assertIn("title `%s`" % card["title"], text)
        self.assertIn("at most %d characters" % picture["maxLength"], text)

    def test_words_the_helpers_reasons_are_the_fixtures(self):
        expected = {}
        for row in WORDS["reasons"]:
            card = "" if row["card"] in (None, "{detail}") else row["card"]
            expected[row["word"]] = (row["picture"], row["phrase"] or "", card)
        self.assertEqual(helper.RECORD_REASONS, expected)
        self.assertEqual(helper.RECORD_REASON_UNKNOWN, WORDS["unknownReason"])
        self.assertEqual(helper.RECORD_LIMIT_WORDS, dict((row["word"], row["limit"]) for row in WORDS["reasons"] if row["limit"]))
        self.assertEqual([helper.RECORD_REASON_DETAILED], [row["word"] for row in WORDS["reasons"] if row["card"] == "{detail}"])
        self.assertEqual((helper.RECORD_PICTURE_SAVED, helper.RECORD_PICTURE_PHRASE, helper.RECORD_PICTURE_NONE,
                          helper.RECORD_LIMIT_MARK), ("saved", "phrase", "none", "{limit}"))

    def test_words_which_words_carry_a_card(self):
        silent = sorted(row["word"] for row in WORDS["reasons"] if row["card"] is None)
        self.assertEqual(silent, sorted(WORDS["noCard"]))
        self.assertEqual(sorted(word for word in helper.RECORD_REASONS if not helper.record_reason_carded(word)), silent)
        for word in ("a_word_from_a_later_build", "", None, 5):
            self.assertTrue(helper.record_reason_carded(word), repr(word))
        for row in WORDS["cards"]:
            self.assertEqual(helper.record_card_sentence(row["word"], row.get("detail"),
                                                         row.get("maxSeconds", AMOUNTS["defaults"]["maxSeconds"]),
                                                         row.get("maxBytes", AMOUNTS["defaults"]["maxBytes"])),
                             row["sentence"], row)
            self.assertEqual(helper.record_reason_carded(row["word"]), row["sentence"] != "", row)

    def test_words_the_helpers_details_are_the_fixtures(self):
        self.assertEqual(list(helper.RECORD_DETAILS.items()), [(row["detail"], row["sentence"]) for row in WORDS["details"]])
        self.assertEqual(helper.RECORD_DETAIL_UNKNOWN, WORDS["unknownDetail"])
        for row in WORDS["details"]:
            self.assertEqual(helper.record_detail_sentence(row["detail"]), row["sentence"])
        unknown = helper.RECORD_DETAILS[WORDS["unknownDetail"]]
        for detail in ("something_new", "", None, 5, ["no_file"]):
            self.assertEqual(helper.record_detail_sentence(detail), unknown, repr(detail))

    def test_words_the_helpers_refusals_are_the_fixtures(self):
        self.assertEqual(helper.RECORD_REFUSALS, dict((row["word"], row["sentence"]) for row in WORDS["refusals"] if "verb" not in row))
        self.assertEqual(helper.RECORD_BUSY, dict((row["verb"], row["sentence"]) for row in WORDS["refusals"] if "verb" in row))
        for row in WORDS["refusals"]:
            self.assertEqual(helper.record_refusal_sentence(row["word"], row.get("verb", "")), row["sentence"], row)
        self.assertEqual(helper.record_refusal_sentence("busy"), "")
        self.assertEqual(helper.record_refusal_sentence("not_a_refusal"), "")
        self.assertEqual(helper.record_refusal_sentence(None), "")

    def test_words_the_helpers_lines_are_the_fixtures(self):
        picture, card = WORDS["picture"], WORDS["card"]

        def shaped(template):
            return template.replace("{minutes}", "%s").replace("{size}", "%s").replace("{phrase}", "%s")
        self.assertEqual((helper.RECORD_OSD_START_WORD, helper.RECORD_OSD_START, helper.RECORD_OSD_SAVED,
                          helper.RECORD_OSD_NOTHING, helper.RECORD_OSD_STOPPED, helper.RECORD_OSD_MAX),
                         (picture["startWord"], picture["start"], shaped(picture["saved"]), picture["nothing"],
                          shaped(picture["stopped"]), picture["maxLength"]))
        self.assertEqual((helper.RECORD_CARD_TITLE, helper.RECORD_CARD_SAVED, helper.RECORD_CARD_NOTHING,
                          helper.RECORD_CARD_GAP, helper.RECORD_CARD_UNANSWERED),
                         (card["title"], shaped(card["saved"]), card["nothing"], card["gap"], card["unanswered"]))

    def test_words_every_sentence_is_plain_text(self):
        # Fixed words for a notification and a reply: ASCII, no markup, no `$`.
        said = [row[2] for row in helper.RECORD_REASONS.values()] + [row[1] for row in helper.RECORD_REASONS.values()]
        said += list(helper.RECORD_DETAILS.values()) + list(helper.RECORD_REFUSALS.values()) + list(helper.RECORD_BUSY.values())
        said += [why for _, why in helper.RECORD_FOLDER_RULES.values()]
        bad = [text for text in said if any(not " " <= ch <= "~" or ch in "$<>&`" for ch in text)]
        self.assertEqual(bad, [])


# ------------------------------------------------------------- the hash

class ChannelHashTest(unittest.TestCase):
    """J1015: the record holds a hash of the start token and the raw id."""

    def test_hash_the_pinned_framing(self):
        self.assertEqual(helper.record_channel_hash("tok", "t:news.us"),
                         "aad6cefb6f5fd7891467644405a19f8205fb6964ca7215bb67a3e59cd1186558")

    def test_hash_the_token_and_the_id_both_decide_it(self):
        base = helper.record_channel_hash("token-1", "t:news.us")
        self.assertEqual(base, helper.record_channel_hash("token-1", "t:news.us"))
        self.assertNotEqual(base, helper.record_channel_hash("token-2", "t:news.us"))
        self.assertNotEqual(base, helper.record_channel_hash("token-1", "t:news.uk"))
        self.assertEqual(len(base), 64)
        self.assertEqual(base.strip("0123456789abcdef"), "")

    def test_hash_no_two_pairs_make_one_message(self):
        pairs = [("ab", "c"), ("a", "bc"), ("abc", ""), ("a", "b:c"), ("a:b", "c"), ("1:a", "1:b"), ("1", "a1:b"),
                 ("a", "b\n"), ("a\n", "b")]
        self.assertEqual(len(set(helper.record_channel_hash(token, ident) for token, ident in pairs)), len(pairs))

    def test_hash_an_old_id_that_holds_a_login_reaches_no_file(self):
        made = helper.record_channel_hash("token-1", "t:qqqqqq:zzzzzz@cdn.test")
        self.assertEqual([word for word in SECRETS + ("cdn",) if word in made], [])
        # An id from JSON can hold a lone surrogate; it hashes as it stands.
        self.assertNotEqual(helper.record_channel_hash("token-1", "t:" + chr(0xD800)),
                            helper.record_channel_hash("token-1", "t:" + chr(0xD801)))

    def test_hash_nothing_is_hashed_from_nothing(self):
        for token, ident in (("", "t:a"), (None, "t:a"), ("tok", None), (5, "t:a"), ("tok", 5), (b"tok", "t:a")):
            with self.assertRaises(ValueError, msg=repr((token, ident))):
                helper.record_channel_hash(token, ident)



class HelpDefaultsTest(unittest.TestCase):
    """J1031 (RS-3): every default a record verb's help names is composed
    from its constant, so the help moves when the constant does."""

    @staticmethod
    def help_of(*verb):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                helper.main(list(verb) + ["--help"])
            except SystemExit:
                pass
        return " ".join(out.getvalue().split())

    def test_the_help_says_the_defaults_the_code_has(self):
        for verb in (("player", "record", "start"), ("player", "record", "toggle")):
            text = self.help_of(*verb)
            self.assertIn("(default %d GiB)" % helper.RECORD_MAX_GIB_DEFAULT, text)
            self.assertIn("(default %d h)" % (helper.RECORD_MAX_MINUTES_DEFAULT // 60), text)
            self.assertIn("(default %d GiB)" % (helper.RECORD_MIN_FREE_BYTES // helper.RECORD_GIB), text)
            self.assertIn("(default: %s); recordings are in its %s folder"
                          % (helper.RECORD_DEFAULT_DIR, helper.RECORD_SUBDIR), text)
        self.assertIn("at most %d," % helper.RECORD_LIST_ROWS, self.help_of("recordings"))

    def test_the_help_moves_with_each_constant(self):
        for name, value, verb, said in (
                ("RECORD_MAX_GIB_DEFAULT", 7, ("player", "record", "start"), "(default 7 GiB)"),
                ("RECORD_MAX_MINUTES_DEFAULT", 90, ("player", "record", "start"), "(default 90 min)"),
                ("RECORD_MAX_MINUTES_DEFAULT", 180, ("player", "record", "toggle"), "(default 3 h)"),
                ("RECORD_MIN_FREE_BYTES", 3 * helper.RECORD_GIB, ("player", "record", "start"), "(default 3 GiB)"),
                ("RECORD_DEFAULT_DIR", "~/Films", ("player", "record", "start"), "(default: ~/Films)"),
                ("RECORD_SUBDIR", "elsewhere", ("recordings", "dir"), "in its elsewhere folder"),
                ("RECORD_LIST_ROWS", 42, ("recordings",), "at most 42,")):
            with self.subTest(name=name, value=value):
                with mock.patch.object(helper, name, value):
                    self.assertIn(said, self.help_of(*verb))

    def test_no_record_help_names_a_number_by_hand(self):
        # Each number in the record verbs' help is one the constants give.
        given = {str(helper.RECORD_MAX_GIB_DEFAULT), str(helper.RECORD_MAX_MINUTES_DEFAULT // 60),
                 str(helper.RECORD_MIN_FREE_BYTES // helper.RECORD_GIB), str(helper.RECORD_LIST_ROWS)}
        for verb in (("player", "record", "start"), ("player", "record", "toggle"), ("player", "record", "stop"),
                     ("player", "record", "ack"), ("player", "record", helper.RECORD_KEEP_VERB),
                     ("player", "record"), ("recordings",), ("recordings", "list"), ("recordings", "dir")):
            text = self.help_of(*verb).split("options:", 1)[-1]
            numbers = {word.strip("(),.;") for word in text.split() if word.strip("(),.;").isdigit()}
            self.assertLessEqual(numbers, given, verb)


if __name__ == "__main__":
    unittest.main()
