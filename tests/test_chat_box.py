#!/usr/bin/env python3
"""The chat in the game: its box, its rows and its file (port/chat_box.h): builds tests/test_chat_box.cpp with
clang-cl and runs it.

Usage:
    python tests/test_chat_box.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gowa  # noqa: E402


class ChatBox(unittest.TestCase):
    def test_all_of_it(self):
        env = gowa.toolchain_env()
        clang = shutil.which("clang-cl", path=env.get("PATH"))
        if not clang:
            if os.environ.get("CI"):
                self.fail("no clang-cl")
            self.skipTest("no clang-cl")
        with tempfile.TemporaryDirectory() as d:
            exe = os.path.join(d, "t.exe")
            r = subprocess.run([clang, "/nologo", "/W4", "/WX", "/EHsc", "/Fe" + exe, "/Fo" + d + os.sep,
                                str(ROOT / "tests" / "test_chat_box.cpp")], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok"))


if __name__ == "__main__":
    unittest.main()
