#!/usr/bin/env python3
"""scripts/modpack.py: the mods' archive\\ and text\\ as one more update, on a made-up game folder.

The folder is test_gametext's: PATCHES (5) and a TPPS5.PSARC with the English text patches, here with the English (UK)
ones beside them (a line fewer) and the .PATCH names of a WAD and a texture stream the updates change. No game file
is used.

Usage:
    python tests/test_modpack.py
"""
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import gametext as gt  # noqa: E402
import modpack  # noqa: E402
import modtools  # noqa: E402
from test_gametext import MSGS, MP, SP, patch, wad_entry  # noqa: E402

SP_GB = gt.WAD_DIR + "R_LANG_EN-GB.WAD.PATCH"
MP_GB = gt.WAD_DIR + "R_LANG_EN-GB_MP.WAD.PATCH"
# English (UK): a line spelt its own way.
MSGS_GB = MSGS.replace(b"Options...", b"Optionz...")


def put(path, data=b"x"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


class Pack(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        self.usr = os.path.join(self.d, "game", "USRDIR")
        os.makedirs(self.usr)
        Path(self.usr, "PATCHES").write_bytes(b"5")
        self.sp, self.mp = patch(MSGS, 0xBBA20), patch(MSGS, 0xCCE40)
        files = {SP: self.sp, MP: self.mp, SP_GB: patch(MSGS_GB, 0xBBA20), MP_GB: patch(MSGS_GB, 0xCCE40),
                 "/WAD/PS3_BE/SHELL.WAD.PATCH": b"an update's patch", "/WAD/PS3_BE/SHELL.TS.PATCH": b"and another"}
        Path(self.usr, "TPPS5.PSARC").write_bytes(gt.psarc_pack(files))
        Path(self.usr, "TPPS.PSARC").write_bytes(gt.psarc_pack({"/DC/PS3_BE/X.DCB": b"the game's"}))
        # The disc's archives: a hero file no update changes, and the DCB an update brings whole again.
        self.disc = os.path.join(self.d, "disc", "USRDIR")
        os.makedirs(self.disc)
        self.hero = bytes(range(256)) * 400
        Path(self.disc, "RESOURCES.PSARC").write_bytes(gt.psarc_pack({"/WAD/PS3_BE/R_X.AS": self.hero,
                                                                      "/DC/PS3_BE/X.DCB": b"the disc's"}))
        self.out = os.path.join(self.d, "built")

    def tearDown(self):
        self.tmp.cleanup()

    def mod(self, name, files):
        root = os.path.join(self.d, "mods", name)
        for rel, data in files.items():
            put(os.path.join(root, rel), data)
        return {"id": name, "archive": os.path.join(root, "archive") if os.path.isdir(os.path.join(root, "archive")) else None,
                "text": os.path.join(root, "text") if os.path.isdir(os.path.join(root, "text")) else None}

    def pack(self, *mods, updates=5):
        res = modpack.pack({"usrdir": self.usr, "disc": self.disc, "updates": updates, "mods": list(mods)}, self.out,
                           log=lambda s: None)
        arc = os.path.join(self.out, "files", "TPPS%d.PSARC" % (updates + 1))
        names = gt.psarc_names(arc) if os.path.isfile(arc) else []
        return res, names, arc

    def test_entries_the_updates_patch_go_in_as_one_step_patches(self):
        a = self.mod("A", {"archive/wad/ps3_be/shell.wad": b"my shell", "archive/WAD/PS3_BE/SHELL.TS": b"my textures",
                           "archive/DC/PS3_BE/X.DCB": b"my dcb", "archive/WAD/PS3_BE/NEW.WAD": b"a new one",
                           "archive/WAD/PS3_BE/OWN.WAD.PATCH": b"its own patch", "archive/Thumbs.db": b"litter"})
        b = self.mod("B", {"archive/WAD/PS3_BE/SHELL.WAD": b"another shell", "archive/OTHER.BIN": b"b's"})
        res, names, arc = self.pack(a, b)
        self.assertEqual(res[0], ["update", 6, 6])
        self.assertIn(["archive", "A", 5, 2, 0, "-"], res)
        self.assertIn(["archive", "B", 1, 0, 1, "/WAD/PS3_BE/SHELL.WAD"], res)   # A, above, has it
        self.assertEqual(sorted(names), ["/DC/PS3_BE/X.DCB", "/OTHER.BIN", "/WAD/PS3_BE/NEW.WAD", "/WAD/PS3_BE/OWN.WAD.PATCH",
                                         "/WAD/PS3_BE/SHELL.TS.PATCH", "/WAD/PS3_BE/SHELL.WAD.PATCH"])
        got = gt.psarc_read(arc, set(names))
        self.assertEqual(got["/WAD/PS3_BE/SHELL.WAD.PATCH"], struct.pack(">HHII", 4, 1, 0x80000000, 8) + b"my shell")
        self.assertEqual(got["/WAD/PS3_BE/OWN.WAD.PATCH"], b"its own patch")
        self.assertEqual((got["/DC/PS3_BE/X.DCB"], got["/WAD/PS3_BE/NEW.WAD"]), (b"my dcb", b"a new one"))
        self.assertEqual(Path(self.out, "files", "PATCHES").read_bytes(), b"6")

    def test_a_patch_with_its_base_goes_in_for_that_copy_of_the_game_only(self):
        mine = bytearray(self.hero)
        mine[1000:1100] = b"\x00" * 100
        mine = bytes(mine) + b"added"
        p = modtools.make_patch(self.hero, mine)
        a = self.mod("A", {"archive/WAD/PS3_BE/R_X.AS.PATCH": p,
                           "archive/WAD/PS3_BE/R_X.AS.PATCH.base": modtools.base_text("/WAD/PS3_BE/R_X.AS", self.hero)})
        res, names, arc = self.pack(a)
        self.assertIn(["archive", "A", 1, 0, 0, "-"], res)
        self.assertEqual(names, ["/WAD/PS3_BE/R_X.AS.PATCH"])   # the .base is not an entry
        got = gt.psarc_read(arc, set(names))["/WAD/PS3_BE/R_X.AS.PATCH"]
        self.assertEqual(modtools.apply_patch(self.hero, got), mine)
        # Made for another copy of the file: left out, and said why.
        b = self.mod("B", {"archive/WAD/PS3_BE/R_X.AS.PATCH": p,
                           "archive/WAD/PS3_BE/R_X.AS.PATCH.base": modtools.base_text("/WAD/PS3_BE/R_X.AS",
                                                                                        self.hero[:-1] + b"?")})
        res, names, _ = self.pack(b)
        self.assertIn(["error", "B", "R_X.AS.PATCH: made for another copy of the file (its SHA-1 differs)"], res)
        self.assertEqual((res[0], names), (["update", 0, 0], []))
        # The file a patch goes over is the newest update's that brings it whole, not the disc's.
        c = self.mod("C", {"archive/DC/PS3_BE/X.DCB.PATCH": modtools.make_patch(b"the game's", b"the mod's"),
                           "archive/DC/PS3_BE/X.DCB.PATCH.base": modtools.base_text("/DC/PS3_BE/X.DCB", b"the game's")})
        d = self.mod("D", {"archive/WAD/PS3_BE/R_Y.AS.PATCH": p,
                           "archive/WAD/PS3_BE/R_Y.AS.PATCH.base": modtools.base_text("/WAD/PS3_BE/R_Y.AS", b"")})
        res, names, _ = self.pack(c, d)
        self.assertIn(["archive", "C", 1, 0, 0, "-"], res)
        self.assertIn(["error", "D", "R_Y.AS.PATCH: the game has no /WAD/PS3_BE/R_Y.AS"], res)
        self.assertEqual(names, ["/DC/PS3_BE/X.DCB.PATCH"])

    def test_text_lines_first_mod_first_and_english_for_both(self):
        a = self.mod("A", {"text/en.tsv": "1.1\tJeda\n2.1\tTekan [XButton] untuk melompat\n3.1\tTidak ada\n"})
        b = self.mod("B", {"text/en-menus.tsv": "1.1\tLain\n2.2\tPilihan...\n"})
        res, names, arc = self.pack(a, b, updates=7)   # a mod brought a seventh update: this is the eighth
        self.assertEqual(res[0][:2], ["update", 8])
        self.assertIn(["text", "A", "EN", 2, 1, "3.1: no such line in the game's text"], res)
        self.assertIn(["text", "B", "EN", 1, 1, "1.1: a mod above has it"], res)
        # English (UK) too, where its lines are: a line it has not is said under EN, not again.
        self.assertIn(["text", "A", "EN-GB", 2, 0, "-"], res)
        self.assertIn(["text", "B", "EN-GB", 1, 1, "1.1: a mod above has it"], res)
        got = gt.psarc_read(arc, {SP, MP, SP_GB, MP_GB})
        self.assertEqual(sorted(got), sorted([SP, MP, SP_GB, MP_GB]))
        for nm in (SP, MP, SP_GB):
            lines = gt.patch_msgs(got[nm]).decode().split("\r\n")
            self.assertIn("Jeda", lines)
            self.assertIn("Tekan [XButton] untuk melompat", lines)
            self.assertIn("Pilihan...", lines)
            self.assertNotIn("Lain", lines)
        self.assertEqual(got[MP][20:24], struct.pack(">I", 0xCCE40))   # each patch keeps its own steps

    def test_a_language_the_game_lacks_and_a_language_a_mod_brings_whole(self):
        a = self.mod("A", {"text/fr/menus.tsv": "1.1\tPause\n"})
        res, names, _ = self.pack(a)
        self.assertIn(["error", "A", "the game has no FR text"], res)
        self.assertEqual(res[0], ["update", 0, 0])   # nothing to pack: no update
        b = self.mod("B", {"archive/WAD/PS3_BE/R_LANG_EN.WAD": b"a whole text"})
        c = self.mod("C", {"text/en-gb.tsv": "1.1\tJeda\n2.1\tTekan [XButton] untuk melompat\n"})
        res, names, _ = self.pack(b, c)
        self.assertIn(["text", "C", "EN-GB", 2, 0, "-"], res)
        c2 = self.mod("C2", {"text/en.tsv": "1.1\tJeda\n"})
        res, _, _ = self.pack(b, c2)
        self.assertIn(["text", "C2", "EN", 0, 1, "B brings the EN text whole"], res)

    def game_with_lists(self):
        """The disc's list of languages, its news, and the English WADs the patches go over."""
        self.lists = b"2 fr FRENCH\r\n18 en-gb GB_ENGLISH\r\n-bootSelect\r\n-extraVRAM\r\n"
        Path(self.disc, "GAME.PSARC").write_bytes(gt.psarc_pack({
            "/WAD/PS3_BE/LANGS_BCES01741.TXT": self.lists, "/WAD/PS3_BE/LANGS_BCUS98232.TXT": b"1 en ENGLISH\r\n",
            "/MOTD/MOTD_EN-GB.TXT": b"the news"}))
        # Of the size the patches are for: their last range ends where the file does.
        Path(self.disc, "RESOURCES.PSARC").write_bytes(gt.psarc_pack({SP_GB[:-6]: bytes(0xBBA20 + 0xC630),
                                                                      MP_GB[:-6]: bytes(0xCCE40 + 0xC630)}))

    def test_a_language_the_game_does_not_have(self):
        self.game_with_lists()
        a = self.mod("A", {"text/id.tsv": "# language: Bahasa Indonesia\n1.1\tJeda\n9999.1\tTidak ada\n"})
        b = self.mod("B", {"text/id-menus.tsv": "1.1\tLain\n2.2\tPilihan...\n"})
        res, names, arc = self.pack(a, b)
        self.assertIn(["language", "A", "id", 11, "Bahasa Indonesia"], res)
        self.assertIn(["text", "A", "ID", 1, 1, "9999.1: no such line in the game's text"], res)
        self.assertIn(["text", "B", "ID", 1, 1, "1.1: a mod above has it"], res)
        wads = [gt.WAD_DIR + "R_LANG_ID.WAD", gt.WAD_DIR + "R_LANG_ID_MP.WAD"]
        # Beside the game's own languages, not over one.
        self.assertEqual(sorted(names), sorted(wads + ["/MOTD/MOTD_ID.TXT", "/MOTD/MOTD_ZH.TXT", "/WAD/PS3_BE/LANGS_BCES01741.TXT",
                                                       "/WAD/PS3_BE/LANGS_BCUS98232.TXT"]))
        got = gt.psarc_read(arc, set(names))
        self.assertEqual(got["/WAD/PS3_BE/LANGS_BCES01741.TXT"],
                         self.lists.replace(b"-bootSelect", b"11 id GB_ENGLISH\r\n-bootSelect") + b"-subtitlesOn\r\n")
        self.assertEqual(got["/WAD/PS3_BE/LANGS_BCUS98232.TXT"], b"1 en ENGLISH\r\n11 id ENGLISH\r\n-subtitlesOn\r\n")
        # The first start's news is by the game's own code for the number, which this release has not.
        self.assertEqual((got["/MOTD/MOTD_ID.TXT"], got["/MOTD/MOTD_ZH.TXT"]), (b"the news", b"the news"))
        for w in wads:
            for ln in ("Jeda", "Pilihan...", "*15297*\r\nBahasa Indonesia"):
                self.assertIn(ln.encode(), got[w])
            self.assertNotIn(b"Lain", got[w])
        # Without its name it is not one; what is said tells how.
        c = self.mod("C", {"text/id.tsv": "1.1\tJeda\n"})
        res, names, _ = self.pack(c)
        self.assertEqual((res[0], names), (["update", 0, 0], []))
        self.assertIn("# language:", res[1][2])

    def test_an_entry_put_in_the_table(self):
        raw = b"3 1 0 4\r\n*1*\r\nPause\r\n*5*\r\nA\r\nB\r\n*9*T\r\nEnd\r\n\0"
        self.assertEqual(gt.with_entry(raw, 7, "Name"),
                         b"4 1 0 5\r\n*1*\r\nPause\r\n*5*\r\nA\r\nB\r\n*7*\r\nName\r\n*9*T\r\nEnd\r\n\0")
        self.assertEqual(gt.with_entry(raw, 5, "Name"),
                         b"3 1 0 3\r\n*1*\r\nPause\r\n*5*\r\nName\r\n*9*T\r\nEnd\r\n\0")
        self.assertEqual(gt.with_entry(raw, 12, "Name"),
                         b"4 1 0 5\r\n*1*\r\nPause\r\n*5*\r\nA\r\nB\r\n*9*T\r\nEnd\r\n*12*\r\nName\r\n\0")

    # --- a mod built into the disc's archives: the updates' patches do not fit its files (issue #113) ---

    def changed_disc(self):
        """An update that patches two WADs, a texture stream and the English, and the disc's archives as they are and
        with a mod built in: {name: bytes} of each."""
        e = [wad_entry(n, b, 1) for n, b in (("first", b"1" * 40), ("camera", b"c" * 100), ("last", b"z" * 50))]
        wad, new = b"".join(e), wad_entry("camera", b"the update's", 1)
        # the update's camera in place of the disc's, by the places of what is around it
        steps = [(0, len(e[0])), (0x80000000, len(new)), (len(e[0] + e[1]), len(e[2]))]
        whole = struct.pack(">HH", 4, 3) + b"".join(struct.pack(">II", *s) for s in steps) + new
        # one whose own data starts inside an entry
        cut = struct.pack(">HHIIII", 4, 2, 0, 80, 0x80000000, 7) + b"x" * 7
        cut = cut[:4] + struct.pack(">IIIIII", 0, 80, 0x80000000, 7, 87, len(wad) - 87) + b"x" * 7
        cut = struct.pack(">HH", 4, 3) + cut[4:]
        lang = bytearray(0xBBA20 + 0xC630)
        put(os.path.join(self.usr, "TPPS5.PSARC"), gt.psarc_pack({
            "/WAD/PS3_BE/R_A.WAD.PATCH": whole, "/WAD/PS3_BE/R_B.WAD.PATCH": cut, SP: self.sp,
            "/WAD/PS3_BE/R_A.TS.PATCH": struct.pack(">HHIIII", 4, 2, 0, 90, 0x80000000, 2) + b"ts"}))
        game = {"/WAD/PS3_BE/R_A.WAD": wad, "/WAD/PS3_BE/R_B.WAD": wad, "/WAD/PS3_BE/R_A.TS": b"t" * 90,
                SP[:-6]: bytes(lang), "/WAD/PS3_BE/R_C.WAD": b"no update changes it"}
        bigger = wad_entry("first", b"1" * 40 + b"mod" * 40, 1)
        msgs = MSGS.replace(b"Pause", "\u0648\u0642\u0641\r\nx".encode()).replace(b"[XButton]", b"[OButton]")
        msgs = msgs.replace(b"*9*", b"*8000*")
        mod = dict(game)
        mod["/WAD/PS3_BE/R_A.WAD"] = bigger + e[1] + e[2]
        mod["/WAD/PS3_BE/R_B.WAD"] = bigger + e[1] + e[2]
        mod[SP[:-6]] = wad_entry("MSGS_TXT", msgs) + wad_entry("SMF_0", b"the mod's letters")
        self.fitted = {"/WAD/PS3_BE/R_A.WAD.PATCH": bigger + new + e[2], "/WAD/PS3_BE/R_B.WAD.PATCH": bigger + e[1] + e[2]}
        return game, mod

    def test_the_disc_as_it_is_needs_nothing(self):
        game, _ = self.changed_disc()
        put(os.path.join(self.disc, "RESOURCES.PSARC"), gt.psarc_pack(game))
        self.assertEqual(self.pack()[0], [["update", 0, 0]])

    def test_files_changed_in_the_disc_s_archive(self):
        _, mod = self.changed_disc()
        put(os.path.join(self.disc, "RESOURCES.PSARC"), gt.psarc_pack(mod))
        res, names, arc = self.pack()
        self.assertEqual(sorted(r[1] for r in res if r[0] == "fitted"), ["R_A.WAD", "R_B.WAD", "R_LANG_EN.WAD"])
        self.assertEqual(sorted(names), sorted([*self.fitted, SP]))   # not the texture stream, which fits
        got = {n: modtools.apply_patch(b"", d) for n, d in gt.psarc_read(arc, set(names)).items()}
        for n, want in self.fitted.items():
            self.assertEqual(got[n], want, n)
        ents = [(bytes(h[8:64]).split(b"\0")[0], b) for h, b in gt._wad_entries(got[SP])]
        self.assertEqual(ents[1], (b"SMF_0", b"the mod's letters"))
        text = ents[0][1].decode()
        # The mod's words; the update's in a line with other tokens (2), or where the disc's version has no such entry (9).
        self.assertTrue(text.startswith("4 1 1 10\r\n*1*\r\n\u0648\u0642\u0641\r\nx\r\n*2*T\r\nPress [XButton] to jump"))
        self.assertTrue(text.endswith("*9*\r\n[[F:2]]\r\n[*]\r\nBreakable!\r\n\0"))
        self.assertNotIn("*8000*", text)

    def test_a_changed_archive_a_mod_brings(self):
        game, mod = self.changed_disc()
        put(os.path.join(self.disc, "RESOURCES.PSARC"), gt.psarc_pack(game))
        over = os.path.join(self.d, "mods", "Arabic", "files")
        put(os.path.join(over, "resources.psarc"), gt.psarc_pack(mod))
        m = self.mod("M", {"archive/WAD/PS3_BE/R_A.WAD": b"a whole one", "text/en.tsv": "1.1\tJeda\n"})
        inp = os.path.join(self.d, "input.txt")
        put(inp, "usrdir\t%s\ndisc\t%s\nupdates\t5\nover\t%s\nmod\tM\t%s\t%s\n"
            % (self.usr, self.disc, over, m["archive"], m["text"]))
        self.assertEqual(modpack.main(["modpack.py", inp, self.out]), 0)
        res = [r.split("\t") for r in Path(self.out, "result.txt").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(sorted(r[1] for r in res if r[0] == "fitted"), ["R_B.WAD", "R_LANG_EN.WAD"])   # R_A is M's
        arc = os.path.join(self.out, "files", "TPPS6.PSARC")
        self.assertEqual(modtools.apply_patch(b"", gt.psarc_read(arc, {"/WAD/PS3_BE/R_A.WAD.PATCH"})
                                              ["/WAD/PS3_BE/R_A.WAD.PATCH"]), b"a whole one")
        # Lines of text are for the game's own English: not over a changed one.
        self.assertIn(["text", "M", "EN", "0", "1", "RESOURCES.PSARC brings the EN text whole"], res)

    def test_a_mod_s_own_update_that_fits_the_changed_disc(self):
        _, mod = self.changed_disc()
        put(os.path.join(self.disc, "RESOURCES.PSARC"), gt.psarc_pack({SP[:-6]: mod[SP[:-6]]}))
        over = os.path.join(self.d, "mods", "Arabic", "files")
        # its .PATCH has all of the file in its own data, and takes nothing of the disc's
        put(os.path.join(over, "TPPS5.PSARC"), gt.psarc_pack({SP: modpack.one_step(b"the 1.12 text")}))
        cfg = {"usrdir": self.usr, "disc": self.disc, "updates": 5, "mods": []}
        self.assertEqual(modpack.pack({**cfg, "over": [over]}, self.out, log=lambda s: None), [["update", 0, 0]])
        self.assertEqual(modpack.pack({**cfg, "over": []}, self.out, log=lambda s: None)[0], ["update", 6, 1])

    def test_a_subtitle_the_update_times_anew_keeps_the_mod_s_words(self):
        mod = b"3 1 0 3\r\n*1*\r\n[[S:A:*]]\r\nMine\r\n*2*\r\nPress [XButton] mine\r\nMine too\r\n*3*\r\nOne\r\nTwo\r\n\0"
        new = (b"3 2 0 4\r\n*1*\r\n[[S:A:0-90]]\r\nYours\r\n*2*\r\nPress [OButton]\r\nYours too\r\n"
               b"*3*\r\n[[S:B:*]]\r\nOne only\r\n\0")
        self.assertEqual(gt.merged_table(mod, new), (
            b"3 2 0 4\r\n*1*\r\n[[S:A:0-90]]\r\nMine\r\n*2*\r\nPress [OButton]\r\nMine too\r\n"
            b"*3*\r\n[[S:B:*]]\r\nOne only\r\n\0", 2, 1))

    def test_the_start_of_an_entry_and_the_sizes(self):
        data = bytes(range(256)) * 600
        p = os.path.join(self.d, "A.PSARC")
        put(p, gt.psarc_pack({"/A": data, "/B": b"b"}))
        self.assertEqual(gt.psarc_sizes(p), {"/A": len(data), "/B": 1})
        for n in (10, 65536, 70000, len(data) + 5):
            self.assertEqual(gt.psarc_read(p, {"/A"}, limit=n), {"/A": data[:n]})

    def test_languages_by_name(self):
        self.assertEqual([modpack.lang_of(n) for n in ("en", "EN-GB-story", "en-story", "es-la", "es_menus", "pt-br.x",
                                                       "english", "zh")],
                         ["EN", "EN-GB", "EN", "ES-LA", "ES", "PT-BR", None, "ZH"])

    def test_the_command(self):
        a = self.mod("A", {"archive/DC/PS3_BE/X.DCB": b"mine", "text/en.tsv": "1.1\tJeda\n"})
        inp = os.path.join(self.d, "input.txt")
        Path(inp).write_text("usrdir\t%s\nupdates\t5\nmod\tA\t%s\t%s\n" % (self.usr, a["archive"], a["text"]),
                             encoding="utf-8")
        self.assertEqual(modpack.main(["modpack.py", inp, self.out]), 0)
        lines = Path(self.out, "result.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "update\t6\t5")   # the DCB, and the two English patches and the two English (UK)
        self.assertIn("archive\tA\t1\t0\t0\t-", lines)
        self.assertIn("text\tA\tEN\t1\t0\t-", lines)
        # Packed again with nothing: the old update is gone.
        Path(inp).write_text("usrdir\t%s\nupdates\t5\n" % self.usr, encoding="utf-8")
        self.assertEqual(modpack.main(["modpack.py", inp, self.out]), 0)
        self.assertEqual(os.listdir(os.path.join(self.out, "files")), [])


if __name__ == "__main__":
    unittest.main()
