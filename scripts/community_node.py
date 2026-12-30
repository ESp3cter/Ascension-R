#!/usr/bin/env python3
"""The community node as one file, Ascension-R-node.pyz: mp_p2p.py's `community` with what it imports, for a machine that
has Python and nothing of this port (docs/COMMUNITY_NODE.md). `gowa.py package` puts it beside the release's zip.

usage: python scripts/community_node.py [--out dist/node/Ascension-R-node.pyz]
"""
import argparse
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "Ascension-R-node.pyz"
FILES = ("scripts/mp_p2p.py", "scripts/mp_chat.py", "scripts/mp_crypt.py", "scripts/mp_dht.py", "scripts/mp_reach.py",
         "scripts/mp_sam.py", "scripts/mp_upnp.py",
         "ps3recomp/tools/np_signaling_server.py")
LICENSES = (("LICENSE", "LICENSE-Ascension-R.txt"), ("ps3recomp/LICENSE", "LICENSE-ps3recomp.txt"))
MAIN = '''import sys
if sys.version_info < (3, 9):
    sys.exit("This needs Python 3.9 or newer; this is %%s." %% sys.version.split()[0])
import mp_p2p
if sys.argv[1:] == ["--version"]:
    print("Ascension-R community node %(version)s")
    sys.exit(0)
print("Ascension-R community node %(version)s. Ctrl+C ends it.", flush=True)
sys.exit(mp_p2p.main(["community"] + sys.argv[1:]))
'''


def version():
    with open(os.path.join(ROOT, "port", "version.h"), encoding="utf-8") as f:
        return re.search(r'#define\s+AR_VERSION\s+"([^"]+)"', f.read()).group(1)


def write(path):
    """The same bytes from the same sources: no times, no paths, LF alone."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    members = [("__main__.py", (MAIN % {"version": version()}).encode())]
    for src, to in [(f, os.path.basename(f)) for f in FILES] + list(LICENSES):
        with open(os.path.join(ROOT, *src.split("/")), "rb") as f:
            members.append((to, f.read().replace(b"\r\n", b"\n")))
    with open(path, "wb") as f:
        f.write(b"#!/usr/bin/env python3\n")
        with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in members:
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.compress_type, info.create_system, info.external_attr = zipfile.ZIP_DEFLATED, 3, 0o644 << 16
                z.writestr(info, data)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Write the community node as one file.")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist", "node", NAME))
    out = write(ap.parse_args(argv).out)
    print("%s, %d bytes" % (out, os.path.getsize(out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
