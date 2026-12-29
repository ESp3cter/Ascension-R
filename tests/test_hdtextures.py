#!/usr/bin/env python3
"""scripts/hdtextures.py (modtools.py hd): what a scope takes from a made-up game, each texture's biggest copy, the
tools' download checked, a run stopped and gone on with, the detail put back. No game file and no download is used:
the upscaler is a stand-in.

Usage:
    python tests/test_hdtextures.py
"""
import contextlib
import hashlib
import io
import os
import random
import re
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gametext as gt  # noqa: E402
import hdtextures as hd  # noqa: E402
import modtools as mt  # noqa: E402
from test_modtools import tex_entry  # noqa: E402

FAKE = r'''
import os, sys
from PIL import Image
src, dst, stop = sys.argv[1], sys.argv[2], sys.argv[3]
if os.path.isfile(stop):
    print("vkCreateDevice failed"); sys.exit(255)
for f in os.listdir(src):
    im = Image.open(os.path.join(src, f))
    im.resize((im.width * 4, im.height * 4), Image.Resampling.BICUBIC).save(os.path.join(dst, f))
'''


def bc1(w, h, seed):
    """BC1 blocks of many colours."""
    r = random.Random(seed)
    return b"".join(struct.pack("<HHI", r.getrandbits(16), r.getrandbits(16), r.getrandbits(32))
                    for _ in range((w // 4) * (h // 4)))


def chain_after(w, h):
    n = 0
    while (w, h) != (1, 1):
        w, h = max(1, w // 2), max(1, h // 2)
        n += ((w + 3) // 4) * ((h + 3) // 4) * 8
    return bytes(n)


def entry(name, w, h, seed):
    lv = bc1(w, h, seed)
    return tex_entry(name, b"DXT1", w, h, lv + chain_after(w, h)), mt.tex_id(lv, 0x86, w, h)


class Hd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import numpy  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("no Pillow or NumPy")

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = os.path.join(t.name, "d\u00e9 [1]")
        self.disc = os.path.join(self.d, "PS3_GAME", "USRDIR")
        os.makedirs(self.disc)
        skin, self.skin = entry("TXSKIN.1.DDS", 128, 64, 1)
        small, self.small = entry("TXSKIN.1.DDS", 64, 64, 2)     # the same texture, smaller, in a level
        wall, self.wall = entry("TXWALL.1.DDS", 64, 128, 3)
        huge, self.huge = entry("TXHUGE.1.DDS", 1024, 64, 4)
        tiny, self.tiny = entry("TXTINY.1.DDS", 32, 32, 5)
        Path(self.disc, "A.PSARC").write_bytes(gt.psarc_pack({"/WAD/PS3_BE/R_HERO00.AS": skin + tiny,
                                                              "/WAD/PS3_BE/LEVEL.WAD": small + wall + huge,
                                                              "/WAD/PS3_BE/R_W_SPARTANSWORDA.WAD": wall}))
        self.fake, self.stop = os.path.join(self.d, "fake.py"), os.path.join(self.d, "stop")
        Path(self.fake).write_text(FAKE)
        tools = os.path.join(self.d, "tools")
        for f in hd.UPSCALER_FILES:
            os.makedirs(os.path.dirname(os.path.join(tools, "realesrgan", f)), exist_ok=True)
            Path(tools, "realesrgan", f).write_bytes(b"")
        p = mock.patch.object(hd, "upscaler_command",
                              lambda t, src, dst, tile=0: [sys.executable, self.fake, src, dst, self.stop])
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(hd, "low_priority", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def hd(self, *more):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mt.main(["hd", "--game", os.path.join(self.d, "PS3_GAME"), "--updates", os.path.join(self.d, "none"),
                            "--tools", os.path.join(self.d, "tools"), "--work", os.path.join(self.d, "work"),
                            "--mod", os.path.join(self.d, "mods", "HD textures"), "--jobs", "2", *more])
        return code, out.getvalue() + err.getvalue()

    def made(self):
        t = Path(self.d, "mods", "HD textures", "textures")
        return sorted(int(f.stem, 16) for f in t.glob("*.dds")) if t.is_dir() else []

    def test_each_scope_and_the_biggest_copies(self):
        code, said = self.hd("--scope", "hero", "--progress")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.made(), [self.skin])                                   # not the tiny one
        self.assertEqual(said.rstrip().splitlines()[-1], "@done")
        self.assertTrue(all(re.match(r"@progress \d+ -?\d+ \S", ln) for ln in said.splitlines() if ln.startswith("@p")))
        self.assertFalse(os.path.exists(os.path.join(self.d, "work")))               # nothing left behind
        self.assertIn("name = HD textures", Path(self.d, "mods", "HD textures", "mod.ini").read_text())
        dds = Path(self.d, "mods", "HD textures", "textures", "%016x.dds" % self.skin).read_bytes()
        self.assertEqual(struct.unpack("<II", dds[12:20]), (128, 256))               # height, width: twice the game's
        code, said = self.hd("--scope", "quick")                                     # the same mod grows
        self.assertEqual(code, 0, said)
        self.assertEqual(self.made(), sorted([self.skin, self.wall]))                # not the smaller copy, not 1024
        self.assertIn("(1 were there)", said)
        code, said = self.hd("--scope", "full")
        self.assertEqual(self.made(), sorted([self.skin, self.wall, self.huge]), said)

    def test_stopped_and_gone_on_with(self):
        with mock.patch.object(hd, "BATCH_FILES", 1):
            Path(self.stop).write_bytes(b"")
            code, said = self.hd("--scope", "full", "--progress")
            self.assertEqual(code, 1)
            self.assertIn("@error the upscaler stopped (255): vkCreateDevice failed", said)
            self.assertNotIn("@done", said)
            os.remove(self.stop)
            tex = Path(self.d, "mods", "HD textures", "textures")
            (tex / "0123456789abcdef.dds.part").write_bytes(b"half")
            with mock.patch.object(hd.mt, "texture_sources", side_effect=AssertionError("read again")):
                code, said = self.hd("--scope", "full")      # what was read of the game is there still
        self.assertEqual(code, 0, said)
        self.assertEqual(len(self.made()), 3)
        self.assertEqual(list(tex.glob("*.part")), [])

    def test_no_tools_and_a_folder_of_somebody_elses(self):
        os.remove(os.path.join(self.d, "tools", "realesrgan", hd.UPSCALER_EXE))
        code, said = self.hd("--progress")
        self.assertEqual(code, hd.EXIT_NO_TOOLS)
        self.assertIn("@missing %d" % hd.UPSCALER["size"], said)
        self.assertIn("43.4 MB", said)
        self.assertEqual(self.made(), [])
        os.makedirs(os.path.join(self.d, "work"))
        Path(self.d, "work", "mine.txt").write_text("keep")
        code, said = self.hd()
        self.assertEqual(code, 1)
        self.assertTrue(os.path.isfile(os.path.join(self.d, "work", "mine.txt")))

    def test_a_download_is_the_file_it_should_be(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("lib/a.txt", "a")
        src = Path(self.d, "x.zip")
        src.write_bytes(b.getvalue())
        item = {"name": "X", "url": src.as_uri(), "size": src.stat().st_size, "sha256": hashlib.sha256(b.getvalue()).hexdigest()}
        got = os.path.join(self.d, "got.zip")
        hd.download(item, got, lambda n: None)
        hd.unpack(got, os.path.join(self.d, "lib"), None)
        self.assertEqual(Path(self.d, "lib", "lib", "a.txt").read_text(), "a")
        for bad in ({"sha256": "0" * 64}, {"size": item["size"] + 1}, {"size": item["size"] - 1}):
            with self.assertRaises(mt.ModError):
                hd.download(dict(item, **bad), os.path.join(self.d, "bad.zip"), lambda n: None)
            self.assertFalse(os.path.exists(os.path.join(self.d, "bad.zip")))
        with zipfile.ZipFile(got, "w") as z:
            z.writestr("../out.txt", "x")
        with self.assertRaises(mt.ModError):
            hd.unpack(got, os.path.join(self.d, "lib"), None)
        self.assertEqual(Path(self.d, "lib", "lib", "a.txt").read_text(), "a")       # the one that was there stays

    def test_the_detail_put_back(self):
        import numpy as np
        from PIL import Image
        src = np.random.default_rng(1).integers(60, 200, (32, 48, 3)).astype(np.uint8)
        flat = np.full((64, 96, 3), 128, np.uint8)                                   # all of it smoothed away
        got = mt.keep_detail(flat, src)
        low = np.stack([np.asarray(Image.fromarray(got[..., c]).resize((48, 32), Image.Resampling.BOX)) for c in range(3)], -1)
        self.assertLess(np.abs(low - src).mean(), np.abs(128.0 - src).mean() * 0.3)
        same = np.repeat(np.repeat(src, 2, 0), 2, 1)                                 # nothing lost: nothing changed
        self.assertLess(np.abs(mt.keep_detail(same, src) - same).max(), 0.01)


if __name__ == "__main__":
    unittest.main()
