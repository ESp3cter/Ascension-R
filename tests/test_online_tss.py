#!/usr/bin/env python3
"""online/tss, the TSS blocks scripts/mp_tss.py builds for the multiplayer (docs/notes/2026-11-22-multiplayer-phase3.md).

Every block blocks.txt names has its JSON file and parses; the Playlist gives every multiplayer mode the Search ids
reach a level list, as the match's level cycle needs ("No valid levels in level cycle" otherwise).

Usage:
    python tests/test_online_tss.py
"""
import json
import unittest
from pathlib import Path

TSS = Path(__file__).resolve().parents[1] / "online" / "tss"


def blocks():
    out = []
    for line in (TSS / "blocks.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name, version = line.split()
            out.append((name, int(version)))
    return out


class OnlineTss(unittest.TestCase):
    def test_every_block_has_its_json(self):
        names = [n for n, _ in blocks()]
        self.assertIn("MatchConfig", names)
        self.assertIn("Playlist", names)
        for name in names:
            with self.subTest(block=name):
                json.loads((TSS / (name + ".json")).read_text(encoding="utf-8"))

    def test_versions_the_game_asks_for(self):
        v = dict(blocks())
        self.assertEqual((v["MatchConfig"], v["Playlist"], v["ProtocolConfig"]), (10, 7, 2))

    def test_a_player_far_away_may_stay(self):
        """The game's own HostCutoffRTT is 400 ms: two players who go over a far node were put out after 5 s."""
        doc = json.loads((TSS / "ProtocolConfig.json").read_text(encoding="utf-8"))
        self.assertEqual(doc, {"Interface": {"HostCutoffRTT": 1000.0}})

    def test_a_search_goes_on_for_ten_minutes(self):
        """The game's own 120 s end in "An error occurred while searching for a match" (#122)."""
        self.assertEqual(json.loads((TSS / "MatchConfig.json").read_text(encoding="utf-8"))["MatchConfig"]["SAMTotalSearchTime"], 600)

    def test_the_marks_are_shown_and_nothing_is_given_away(self):
        """The lobby shows its Marks rows when the server says so; what was sold stays with PSN's answer (#80)."""
        read = lambda name: json.loads((TSS / (name + ".json")).read_text(encoding="utf-8"))
        self.assertIs(read("UiConfig")["UiConfig"]["tattoos"], True)
        self.assertEqual(read("EntitlementConfig"), {"GlobalEntitlements": [], "FutureEntitlements": []})

    def test_playlist_levels_for_every_multiplayer_mode(self):
        doc = json.loads((TSS / "Playlist.json").read_text(encoding="utf-8"))
        modes = {m["GameMode"]: m["Levels"] for m in doc["GameModes"]}
        for mode in ("TFR8", "TFR4", "FFR8", "FFR4", "TCTF8", "THUN2", "THUN1", "FVS2"):
            with self.subTest(mode=mode):
                self.assertTrue(modes.get(mode), mode)
                self.assertTrue(all(isinstance(l, str) and l for l in modes[mode]))
                self.assertEqual(len(set(modes[mode])), len(modes[mode]))
        self.assertEqual(len(modes), len(doc["GameModes"]))   # the game refuses a mode listed twice


if __name__ == "__main__":
    unittest.main()
