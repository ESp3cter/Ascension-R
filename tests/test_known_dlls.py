#!/usr/bin/env python3
"""The report's list of the port's own DLLs (k_own_dlls, port/report.cpp) has every DLL a release puts beside the exe
(scripts/gowa.py): one it does not know would be named as another program's in every log.

Usage:
    python tests/test_known_dlls.py
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gowa  # noqa: E402


class KnownDlls(unittest.TestCase):
    def test_every_shipped_dll_is_known(self):
        src = (ROOT / "port" / "report.cpp").read_text(encoding="utf-8")
        known = set(re.findall(r'"([^"]+)"', re.search(r"k_own_dlls\[\] = \{(.*?)\};", src, re.S)[1]))
        shipped = set(gowa.DXC_DLLS) | set(gowa.VC_DLLS) | set(gowa.FSR_DLLS) | set(gowa.STREAMLINE_DLLS) | \
            {d for _, d in gowa.FFMPEG_DLLS} | {"SDL3.dll", gowa.MODULE_DLL}
        self.assertEqual(set(), {d.lower() for d in shipped} - known)
        self.assertEqual(known, {k.lower() for k in known}, "the list is compared in lower case")


if __name__ == "__main__":
    unittest.main()
