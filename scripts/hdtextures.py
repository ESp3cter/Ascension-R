"""HD textures: a mod of the player's own game, its textures made twice as big on this PC (modtools.py hd).

    modtools.py hd [--scope hero|quick|full] [--get-tools] [--check] [--mod <folder>] [...]

Everything in one go: the textures out of the game's files (modtools.py's reading), an AI upscaler over them, the mod
"HD textures" in the mods folder. Nothing of it is shipped: the pack is made from the player's game and stays theirs.

What it needs and the release does not have is fetched when the player says so (--get-tools), each file from its own
maker's place, at one version, checked against the size and SHA-256 below: Pillow and NumPy from PyPI (not when the
Python that runs this has them), and realesrgan-ncnn-vulkan with its model realesrgan-x4plus from Real-ESRGAN's
releases (the program is under the MIT license, the model under BSD-3-Clause). They go into hd-tools beside the
settings file, and nothing is installed.

It can be stopped at any moment (Ctrl+C, or the process ended) and goes on where it was the next time: a picture is
written whole or not at all, and the ones the mod has are not made again. What it works on is in hd-work beside the
settings file, removed at the end.

--progress says how far it is in the form the launcher reads (gowa.py's kit-build): "@progress <permille> <seconds
left, or -1> <text>", "@done", "@error <text>".
"""
import hashlib
import http.client
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor

import modtools as mt

ESTIMATE = "estimate.txt"  # in the tools' folder, from --check: a line a scope, its name, seconds and MB
EXIT_NO_TOOLS = 3      # --get-tools was not given and something is missing
EXIT_STOPPED = 4       # Ctrl+C: what is made stays

# For each scope: the longer side a texture may have, which files it takes them from (None: all), and, of the EU disc
# with its updates, what there is to do: millions of texels for the upscaler, normal maps' texels, the pack's
# MB, seconds for the reading (docs/notes/2026-12-29-hd-textures-in-one-go.md). A texture of 2048 a side is sharp as it is.
HERO = re.compile(r"^R_(HERO00|KRATOS(CHAIN\w+|OLIVEWT00)|W_(?!SPARTAN|MP)\w+(?<!_MP))\.(AS|WAD)$")
SCOPES = {
    "hero": {"side": 1024, "files": HERO, "texels": 82, "normals": 26, "mb": 380, "read": 10},
    "quick": {"side": 512, "files": None, "texels": 470, "normals": 134, "mb": 1970, "read": 120},
    "full": {"side": 1024, "files": None, "texels": 1400, "normals": 509, "mb": 6320, "read": 120},
}
MIN_SIDE = 64
SCALE = 2
MODEL = "realesrgan-x4plus"
MODEL_SCALE = 4
BATCH_TEXELS = 12 << 20      # handed to the upscaler at once: about a minute's work on a mid-range card
BATCH_FILES = 64
# What it goes down to when the card runs out of memory: one picture at a time instead of two, then smaller tiles too
# (their edges cost a little quality, so not at once). Its own choice
# (a tile of 200 with 1.9 GB of video memory free) takes the free memory of a graphics chip in the CPU for its own (#80).
SMALLER_TILES = (100, 64, 32)
NO_MEMORY = "The graphics card ran out of memory. Close other programs and try again: what is made is kept."
NORMAL_COST = 0.06           # a normal map's texel against one for the upscaler, in time
OVERHEAD = 1.25              # the whole run against the upscaler's own time (the pictures written and read between)
WORK_MB = 2600               # hd-work at its biggest: the textures as the game has them, and a batch's pictures

WHEELS = (
    {"name": "Pillow 13.0.0", "module": "PIL", "from": "pypi.org", "size": 7281830,
     "url": "https://files.pythonhosted.org/packages/50/e2/7ad17747517e4c813dca78257d6bb593466f8231baf1384bc98d92745edb/"
            "pillow-13.0.0-cp314-cp314-win_amd64.whl",
     "sha256": "f7cbb7a64e7ec664775195e4f81923bc8a93d9451b963f844e59118f63147a7a"},
    {"name": "NumPy 2.6.0", "module": "numpy", "from": "pypi.org", "size": 14277821,
     "url": "https://files.pythonhosted.org/packages/48/1d/aeee1f52708337ff427aefb5b69e9eb32f78c03cae4bfdaa6c3740fe0d0a/"
            "numpy-2.6.0-cp314-cp314-win_amd64.whl",
     "sha256": "5b527e3b2b601d6c9cd38ff18bdc06c8a78f22d79f2c691044d0e21302c57774"},
)
WHEELS_FOR = (3, 14)         # the Kit's Python (gowa.py's KIT_PYTHON)
UPSCALER = {
    "name": "Real-ESRGAN ncnn Vulkan 20220424", "from": "github.com/xinntao/Real-ESRGAN", "size": 45474481,
    "url": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"
           "realesrgan-ncnn-vulkan-20220424-windows.zip",
    "sha256": "abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d"}
UPSCALER_EXE = "realesrgan-ncnn-vulkan.exe"
UPSCALER_FILES = (UPSCALER_EXE, "vcomp140.dll", "README_windows.md",
                  "models/%s.bin" % MODEL, "models/%s.param" % MODEL)


# ---------------------------------------------------------------------------
# saying how far it is
# ---------------------------------------------------------------------------

class Say:
    """What is shown: lines for a console, or the launcher's @progress."""

    def __init__(self, progress):
        self.progress, self.last, self.shown = progress, None, 0.0

    def line(self, text):
        print(text, flush=True)

    def at(self, permille, left, text):
        permille = max(0, min(1000, int(permille)))
        now = time.time()
        if self.progress:
            if (permille, text) != self.last or now - self.shown >= 5:
                self.last, self.shown = (permille, text), now
                print("@progress %d %d %s" % (permille, int(left) if left is not None else -1, text), flush=True)
        elif now - self.shown >= 15 or (self.last and self.last[1] != text):
            self.last, self.shown = (permille, text), now
            print("  %5.1f%%  %s%s" % (permille / 10.0, text, "" if left is None else ", %s left" % span(left)), flush=True)


def span(seconds):
    m = int(seconds / 60 + 0.5)
    return "under a minute" if m < 1 else "%d min" % m if m < 90 else "%.1f h" % (seconds / 3600.0)


# ---------------------------------------------------------------------------
# what the release does not have
# ---------------------------------------------------------------------------

def data_folder():
    """Where the settings file is: hd-tools and hd-work go beside it."""
    ini = mt.settings_file()
    if ini:
        return os.path.dirname(ini)
    raise mt.ModError("no settings file: start Ascension-R once first (or name the folders with --tools, --work, --mod)")


def mods_folder():
    """The folder the game takes mods from (port/mods.cpp mods_folder): [mods] folder, else mods beside the settings."""
    ini = mt.settings_file()
    v = mt.settings_value(ini, "mods", "folder") if ini else None
    v = os.environ.get("GOWA_MODS_DIR") or v
    return os.path.join(data_folder(), v) if v else os.path.join(data_folder(), "mods")


def fetched_libraries():
    """The libraries an earlier `hd --get-tools` put beside the settings file, for modtools.py upscale."""
    try:
        Tools(os.path.join(data_folder(), "hd-tools")).use()
    except mt.ModError:
        pass


def have_module(name):
    import importlib.util
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


class Tools:
    def __init__(self, folder):
        self.folder = os.path.abspath(folder)
        self.python = os.path.join(self.folder, "python-%d.%d" % WHEELS_FOR)
        self.upscaler = os.path.join(self.folder, "realesrgan")

    def use(self):
        """The libraries fetched before, for this Python (and the ones it starts: they take its path)."""
        if sys.version_info[:2] == WHEELS_FOR and os.path.isdir(self.python) and self.python not in sys.path:
            sys.path.insert(0, self.python)

    def missing(self):
        self.use()
        out = [w for w in WHEELS if not have_module(w["module"])]
        if out and sys.version_info[:2] != WHEELS_FOR:
            raise mt.ModError("this Python (%d.%d) has no %s: python -m pip install pillow numpy, or use the Kit's own "
                              "(modtools.bat)" % (sys.version_info[0], sys.version_info[1],
                                                  " and no ".join(w["module"] for w in out)))
        if not all(os.path.isfile(os.path.join(self.upscaler, f)) for f in UPSCALER_FILES):
            out.append(UPSCALER)
        return out

    def fetch(self, items, say):
        total, done = sum(i["size"] for i in items), 0
        for i in items:
            os.makedirs(self.folder, exist_ok=True)
            name = os.path.join(self.folder, i["url"].rsplit("/", 1)[1])
            text = "Downloading what it needs"

            def step(n, base=done, text=text):
                say.at(20.0 * (base + n) / total, None, text)
            step(0)
            download(i, name, step)
            if i is UPSCALER:
                unpack(name, self.upscaler, UPSCALER_FILES)
            else:
                unpack(name, self.python, None)
            os.remove(name)
            done += i["size"]
        self.use()
        import importlib
        importlib.invalidate_caches()


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


TRIES, WAIT = 5, 1.0         # a download gives up after so many tries that brought nothing; the first wait, then twice it


def download(item, path, step):
    """The file at item's address, its size and SHA-256 as they have to be, or ModError. A connection that breaks is
    made again and goes on where it was, at once or the next time this is called."""
    part = path + ".part"
    if not file_size(part) <= item["size"]:
        os.remove(part)
    resumed = file_size(part) > 0
    while True:
        why = receive(item, part, step)
        if why:
            raise mt.ModError("%s could not be downloaded: %s. What is here already is kept: try again to go on" % (
                item["name"], why))
        if file_size(part) == item["size"] and sha256_of(part) == item["sha256"]:
            os.replace(part, path)
            return
        os.remove(part)
        if not resumed:
            raise mt.ModError("%s is not the file it should be (its size or SHA-256 is another): not used" % item["name"])
        resumed = False                 # its beginning was of an earlier time: once more, from nothing


def file_size(path):
    return os.path.getsize(path) if os.path.isfile(path) else 0


def receive(item, part, step):
    """The rest of item into part; None, or why it did not come."""
    idle, wait = 0, WAIT
    while True:
        had = file_size(part)
        if had >= item["size"]:
            return None
        try:
            if receive_once(item, part, had, step):
                return None
            why = "the connection ended early"
        except urllib.error.HTTPError as e:
            why = e
            if e.code == 416 and had:   # not a place in the file there is now
                os.remove(part)
            elif e.code < 500 and e.code not in (408, 425, 429):
                return why
        except (OSError, http.client.HTTPException) as e:
            why = e
            if "CERTIFICATE_VERIFY_FAILED" in str(e):
                return by_curl(item, part, why)
        if file_size(part) > had:
            idle, wait = 0, WAIT
        else:
            idle += 1
            if idle >= TRIES:
                return by_curl(item, part, why)
        time.sleep(wait)
        wait *= 2


def receive_once(item, part, had, step):
    """One connection; whether it brought the file to its end."""
    ask = urllib.request.Request(item["url"], headers={"Range": "bytes=%d-" % had} if had else {})
    with urllib.request.urlopen(ask, timeout=30) as r:
        goes_on = had and getattr(r, "status", None) == 206 and \
            (r.headers.get("Content-Range") or "").startswith("bytes %d-" % had)
        n = had if goes_on else 0
        try:
            f = open(part, "ab" if goes_on else "wb")
        except OSError as e:
            raise mt.ModError("%s cannot be written: %s" % (part, e))
        with f:
            whole = r.headers.get("Content-Length")
            whole = n + int(whole) if whole and whole.isdigit() else None
            while n <= item["size"]:
                b = r.read(1 << 16)
                if not b:
                    break
                try:
                    f.write(b)
                    f.flush()
                except OSError as e:
                    raise mt.ModError("%s cannot be written: %s" % (part, e))
                n += len(b)
                step(min(n, item["size"]))
    return n >= item["size"] or n == whole      # a file of another length is there too: its SHA-256 says so


def by_curl(item, part, why):
    """The last way: Windows' own curl. It has Windows fetch a root certificate Python does not know (Python knows only
    those Windows has so far), and it is let through by some programs that break Python's connections."""
    curl = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")
    if not os.path.isfile(curl) or not item["url"].startswith("https:"):
        return why
    r = subprocess.run([curl, "-sSfL", "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "20",
                        "--speed-limit", "1", "--speed-time", "30", "--retry", "2", "-C", "-", "-o", part, item["url"]],
                       stdin=subprocess.DEVNULL)
    return why if r.returncode else None


def unpack(archive, folder, only):
    """An archive's files (only: these alone) into a folder, which is there only when all of it is."""
    new = folder + ".new"
    shutil.rmtree(new, ignore_errors=True)
    if only is None and os.path.isdir(folder):   # the second library beside the first
        shutil.copytree(folder, new)
    with zipfile.ZipFile(archive) as z:
        names = z.namelist() if only is None else list(only)
        for n in names:
            if n.startswith(("/", "\\")) or ".." in re.split(r"[\\/]", n) or ":" in n:
                raise mt.ModError("%s: a file outside its folder: %s" % (os.path.basename(archive), n))
            z.extract(n, new)
    shutil.rmtree(folder, ignore_errors=True)
    os.replace(new, folder)


# ---------------------------------------------------------------------------
# the game's textures
# ---------------------------------------------------------------------------

_W = {}


def _worker(paths, disc=None, updates=None, out=None, side=0):
    """A pool's process: this one's path for its libraries, and what the reading of the game's files needs."""
    for p in reversed(paths):
        if p not in sys.path:
            sys.path.insert(0, p)
    if disc:
        _W.update(disc=disc, updates=updates, upd=mt.update_files(updates), out=out, side=side)


def _read_source(source):
    """One file's textures, each one's biggest copy written into the work folder when it is no bigger than the scope
    takes: [(name, w, h, the file written or None)]."""
    best = {}
    for name, fmt, w, h, level in mt.source_textures(source, _W["upd"], _W["disc"], _W["updates"]):
        k = name.upper()
        if w * h > best.get(k, (0,))[0]:
            best[k] = (w * h, fmt, w, h, level)
    out = []
    for k, (area, fmt, w, h, level) in best.items():
        f = None
        if MIN_SIDE <= min(w, h) and max(w, h) <= _W["side"]:
            f = "%016x_%dx%d_%02X.dds" % (mt.tex_id(level, fmt, w, h), w, h, fmt)
            path = os.path.join(_W["out"], f)
            if not os.path.isfile(path):
                tmp = "%s.%d.part" % (path, os.getpid())
                with open(tmp, "wb") as g:
                    g.write(mt.dds_of_level(fmt, w, h, level))
                try:
                    os.replace(tmp, path)
                except OSError:   # another process has just written the same one
                    os.remove(tmp)
        out.append((k, w, h, f))
    return out


def game_mark(disc, updates, scope):
    """What the work folder's textures were read from: another game, update or scope is read again."""
    arcs = []
    for d in (disc, updates):
        if d and os.path.isdir(d):
            arcs += [(f.upper(), os.path.getsize(os.path.join(d, f))) for f in sorted(os.listdir(d))
                     if f.upper().endswith(".PSARC")]
    return hashlib.sha256(json.dumps([scope, SCOPES[scope]["side"], arcs]).encode()).hexdigest()


def read_textures(disc, updates, scope, folder, jobs, say):
    """The scope's textures from the game's files into the work folder, each at its biggest."""
    mark, want = os.path.join(folder, "read.txt"), game_mark(disc, updates, scope)
    dump = os.path.join(folder, "game")
    if os.path.isfile(mark):
        with open(mark, encoding="ascii", errors="replace") as f:
            if f.read().strip() == want:
                return dump
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(dump)
    files = SCOPES[scope]["files"]
    src = [s for s in mt.texture_sources(disc, updates, log=say.line)
           if files is None or files.match(re.split(r"[\\/]", s[0])[-1].upper())]
    if not src:
        raise mt.ModError("no textures' files in %s" % disc)
    text = "Reading the game's textures"
    say.at(20, None, text)
    biggest, written = {}, {}
    with ProcessPoolExecutor(jobs, initializer=_worker, initargs=(list(sys.path), disc, updates, dump,
                                                                 SCOPES[scope]["side"])) as pool:
        for n, got in enumerate(pool.map(_read_source, src), 1):
            for k, w, h, f in got:
                biggest[k] = max(biggest.get(k, 0), w * h)
                if f:
                    written.setdefault(f, {})[k] = w * h
            say.at(20 + 60.0 * n / len(src), None, text)
    for f, names in written.items():   # a smaller copy of a texture another file holds bigger
        if all(area < biggest[k] for k, area in names.items()):
            os.remove(os.path.join(dump, f))
    with open(mark, "w", encoding="ascii") as f:
        f.write(want + "\n")
    return dump


def _sort_one(path):
    """A texture's kind (texture_kind), and what its texels are."""
    np, Image = mt.imaging()
    m = mt.DUMP_NAME.match(os.path.basename(path))
    w, h, fmt = int(m.group(2)), int(m.group(3)), int(m.group(4), 16)
    a = np.asarray(Image.open(path).convert("RGBA"))
    return mt.texture_kind(a, fmt, w, h, MIN_SIDE), hashlib.sha1(a.tobytes() + struct.pack("<II", w, h)).hexdigest()


def sort_textures(dump, pool, say):
    """The pictures to make, the ones with the same texels once: [Job], the others' ids in job.others."""
    names = sorted(n for n in os.listdir(dump) if mt.DUMP_NAME.match(n))
    groups = {}
    paths = [os.path.join(dump, n) for n in names]
    for n, (path, (kind, key)) in enumerate(zip(paths, pool.map(_sort_one, paths, chunksize=16)), 1):
        say.at(80 + 20.0 * n / len(paths), None, "Sorting the textures")
        if kind not in mt.KINDS:
            continue
        m = mt.DUMP_NAME.match(os.path.basename(path))
        tid = m.group(1).lower()
        if key in groups:
            groups[key].others.append(tid)
            continue
        j = groups[key] = mt.Job(path, tid, int(m.group(2)), int(m.group(3)), int(m.group(4), 16), kind, SCALE)
        j.others = []
    return list(groups.values())


# ---------------------------------------------------------------------------
# the upscaler
# ---------------------------------------------------------------------------

def low_priority():
    """This process and what it starts, below what else the PC does."""
    if os.name == "nt":
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)   # BELOW_NORMAL_PRIORITY_CLASS


class NoCardMemory(mt.ModError):
    pass


def upscaler_command(tools, src, dst, tile=0, single=False):
    cmd = [os.path.join(tools.upscaler, UPSCALER_EXE), "-i", src, "-o", dst, "-s", str(MODEL_SCALE), "-n", MODEL]
    return cmd + (["-t", str(tile)] if tile else []) + (["-j", "1:1:2"] if single else [])


class Upscaler:
    """The upscaler, in smaller tiles from where the card first ran out of memory on."""

    def __init__(self, tools, tile, say):
        self.tools, self.say, self.took = tools, say, 0.0
        self.steps = [(tile, False), (tile, True)] + [(t, True) for t in SMALLER_TILES if not tile or t < tile]

    def run(self, src, dst, watch=None):
        while True:
            t = time.time()
            try:
                said = run_upscaler(upscaler_command(self.tools, src, dst, *self.steps[0]), watch)
                self.took = time.time() - t     # without the tries before it
                return said
            except NoCardMemory as e:
                # Without memory it may also give back pictures that are wrong: none of this try is kept.
                for f in os.listdir(dst):
                    os.remove(os.path.join(dst, f))
                self.say.line(str(e))
                if len(self.steps) == 1:
                    raise NoCardMemory(NO_MEMORY) from None
                del self.steps[0]
                self.say.line("the graphics card ran out of memory: again, one picture at a time%s" % (
                    ", in tiles of %d" % self.steps[0][0] if self.steps[0][0] else ""))


def run_upscaler(cmd, watch=None):
    """The upscaler to its end, watch() called now and then. ModError when it fails, with what it said last;
    NoCardMemory when the card had no memory for it, whatever it ended with."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    said, short = [], []

    def drain():
        for raw in p.stdout:
            t = raw.decode("utf-8", "replace").strip()
            if re.search(r"\bvk\w+ failed -[12]\b", t):     # VK_ERROR_OUT_OF_HOST_MEMORY, _DEVICE_MEMORY
                short.append(t)
            if t and not t.endswith("%"):
                said.append(t)
                del said[:-8]
    t = threading.Thread(target=drain, daemon=True)
    t.start()
    try:
        while True:
            try:
                p.wait(1.0)
                break
            except subprocess.TimeoutExpired:
                if watch:
                    watch()
    except BaseException:   # stopped: not left running
        p.kill()
        p.wait()
        raise
    t.join(5)
    if not t.is_alive():
        p.stdout.close()
    if short:
        raise NoCardMemory("the upscaler ended with %d: %s" % (p.returncode, short[0]))
    if p.returncode:
        raise mt.ModError("the upscaler stopped (%d): %s" % (p.returncode, " | ".join(said) or "it said nothing"))
    return " | ".join(said)


def _pad_out(args):
    """A texture's padded texels as the upscaler takes them."""
    _, Image = mt.imaging()
    job, path = args
    Image.fromarray(mt.prepare(job, False)["rgb"], "RGB").save(path, compress_level=1)


def _finish_one(args):
    """The upscaler's picture (None: a normal map, made here) into the mod."""
    np, Image = mt.imaging()
    job, up, out_dir = args
    rgb = None
    if up:
        with Image.open(up) as im:
            rgb = np.asarray(im.convert("RGB"))
    _, size = mt.finish(job, mt.prepare(job, False), rgb, "dds", out_dir, detail=bool(up))
    return job.id, size


def batches(jobs):
    """The upscaler's jobs in groups of about BATCH_TEXELS."""
    part, texels = [], 0
    for j in jobs:
        n = j.w * j.h
        if part and (texels + n > BATCH_TEXELS or len(part) >= BATCH_FILES):
            yield part
            part, texels = [], 0
        part.append(j)
        texels += n
    if part:
        yield part


def made_already(out_dir, tid):
    return any(os.path.isfile(os.path.join(out_dir, tid + e)) for e in (".dds", ".png"))


def _finish_left(a):
    """One the upscaler had given back when a run was stopped: finished when it is whole (its last may not be)."""
    np, Image = mt.imaging()
    try:
        with Image.open(a[1]) as im:
            im.load()
    except (OSError, SyntaxError, ValueError):
        return
    _finish_one(a)


def finish_left(jobs, work, out_dir, pool):
    """What the batches a stopped run left in the work folder have, into the mod; their folders removed."""
    by_id = {j.id: j for j in jobs}
    old = [e.path for e in os.scandir(work) if e.is_dir() and re.fullmatch(r"batch\d+", e.name)]
    left = []
    for d in old:
        out = os.path.join(d, "out")
        for f in sorted(os.listdir(out)) if os.path.isdir(out) else ():
            j = by_id.get(os.path.splitext(f)[0])
            if j and f.endswith(".png") and not made_already(out_dir, j.id):
                left.append((j, os.path.join(out, f), out_dir))
    list(pool.map(_finish_left, left))
    for d in old:
        shutil.rmtree(d, ignore_errors=True)


def write_ini(mod):
    ini = os.path.join(mod, "mod.ini")
    if not os.path.isfile(ini):
        with open(ini, "w", encoding="utf-8", newline="\n") as f:
            f.write("[mod]\nname = %s\ndescription = Your game's own textures, made twice as big on this PC with "
                    "Real-ESRGAN. For you alone: they are the game's.\n" % os.path.basename(os.path.abspath(mod)))


def note_made(mod, scope):
    """The mod.ini's `made`: the scopes that are whole in it, which the launcher shows. The rest of it stays."""
    ini = os.path.join(mod, "mod.ini")
    made = set((mt.settings_value(ini, "mod", "made") or "").split()) | {scope}
    with open(ini, encoding="utf-8-sig") as f:
        lines = [ln for ln in f.read().splitlines() if not re.match(r"\s*made\s*=", ln, re.I)]
    at = next((n for n, ln in enumerate(lines) if ln.strip().lower() == "[mod]"), -1) + 1
    lines.insert(at, "made = " + " ".join(s for s in ("hero", "quick", "full") if s in made))
    with open(ini + ".part", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(ini + ".part", ini)


def write_aliases(out_dir, jobs):
    """The textures with the same texels as one made, in aliases.txt."""
    path = os.path.join(out_dir, "aliases.txt")
    have, text = mt.read_aliases(path)
    add = ["%s %s" % (o, j.id) for j in jobs for o in j.others if o not in have and made_already(out_dir, j.id)]
    if add:
        with open(path + ".part", "w", encoding="utf-8", newline="\n") as f:
            f.write(text or "# <texture id> <the picture it takes: the id of one in this folder, or a file here>\n")
            if text and not text.endswith("\n"):
                f.write("\n")
            f.write("\n".join(add) + "\n")
        os.replace(path + ".part", path)
    return len(add)


def make(jobs, upscaler, mod, work, pool, say):
    """The mod's pictures: the normal maps by Lanczos and the rest through the upscaler, each batch finished by the
    pool while the upscaler has the next."""
    out_dir = os.path.join(mod, "textures")
    os.makedirs(out_dir, exist_ok=True)
    write_ini(mod)
    for f in os.listdir(out_dir):   # one the last run was stopped in
        if f.endswith((".part", ".part.png")):
            os.remove(os.path.join(out_dir, f))
    finish_left(jobs, work, out_dir, pool)
    todo = [j for j in jobs if not made_already(out_dir, j.id)]
    normals = [j for j in todo if j.kind == "normal"]
    rest = sorted((j for j in todo if j.kind != "normal"), key=lambda j: j.id)
    cost = lambda j: j.w * j.h * (NORMAL_COST if j.kind == "normal" else 1.0)   # noqa: E731
    total = sum(map(cost, todo)) or 1.0
    t0, state = time.time(), {"done": 0.0, "size": 0, "n": 0}
    text = "Making the textures"

    def show(extra=0.0):
        done = state["done"] + extra
        spent = time.time() - t0
        left = spent * (total - done) / done if done > total * 0.004 and spent > 20 else None
        say.at(100 + 895.0 * done / total, left, text)
    show()
    # The normal maps and what the upscaler has given back, on the CPU while the card works.
    waiting = [(pool.submit(_finish_one, (j, None, out_dir)), j, None) for j in normals]

    def settle(block=False, keep=()):
        """The pool's finished pictures counted, and their batch's folders removed once it is through."""
        still = []
        for fut, j, d in waiting:
            if fut.done() or (block and d not in keep):
                _, size = fut.result()
                state["size"] += size
                state["n"] += 1
                if j.kind == "normal":
                    state["done"] += cost(j)
            else:
                still.append((fut, j, d))
        waiting[:] = still
        busy = {d for _, _, d in still}
        for d in [d for d in folders if d not in busy and d not in keep]:
            shutil.rmtree(d, ignore_errors=True)
            folders.remove(d)
    folders = []
    for k, part in enumerate(batches(rest)):
        d = os.path.join(work, "batch%d" % k)
        shutil.rmtree(d, ignore_errors=True)
        src, dst = os.path.join(d, "in"), os.path.join(d, "out")
        os.makedirs(src)
        os.makedirs(dst)
        folders.append(d)
        list(pool.map(_pad_out, [(j, os.path.join(src, j.id + ".png")) for j in part]))

        def watch(part=part, dst=dst, d=d):
            settle(keep=(d,))
            show(sum(cost(j) for j in part if os.path.isfile(os.path.join(dst, j.id + ".png"))))
        said = upscaler.run(src, dst, watch)
        for j in part:
            up = os.path.join(dst, j.id + ".png")
            if not os.path.isfile(up):
                raise mt.ModError("the upscaler made nothing of a texture%s" % (": " + said if said else ""))
        state["done"] += sum(map(cost, part))
        while len(folders) > 2:      # no more than two batches' pictures on the disk
            settle(block=True, keep=(d,))
        waiting += [(pool.submit(_finish_one, (j, os.path.join(dst, j.id + ".png"), out_dir)), j, d) for j in part]
        show()
    settle(block=True)
    aliases = write_aliases(out_dir, jobs)
    return state["n"], len(jobs) - len(todo), aliases, state["size"], time.time() - t0


# ---------------------------------------------------------------------------
# before it starts: how long, how much
# ---------------------------------------------------------------------------

def measure(upscaler, work):
    """Seconds a million texels takes the upscaler on this PC: one small picture (its start, the card's shaders) and
    then nine, the difference being the work."""
    np, Image = mt.imaging()
    yy, xx = np.mgrid[0:256, 0:256]
    pic = Image.fromarray(np.stack([(xx * yy) & 255, xx ^ yy, (xx + yy) & 255], -1).astype(np.uint8), "RGB")
    took = []
    for n in (1, 9):
        d = os.path.join(work, "measure")
        shutil.rmtree(d, ignore_errors=True)
        src, dst = os.path.join(d, "in"), os.path.join(d, "out")
        os.makedirs(src)
        os.makedirs(dst)
        for i in range(n):
            pic.save(os.path.join(src, "%d.png" % i))
        upscaler.run(src, dst)
        took.append(upscaler.took)
        if len(os.listdir(dst)) != n:
            raise mt.ModError("the upscaler made nothing on this PC's graphics card")
        shutil.rmtree(d, ignore_errors=True)
    return max(took[1] - took[0], 0.01) / (8 * 256 * 256 / 1e6)


def free_mb(path):
    p = os.path.abspath(path)
    while not os.path.isdir(p):
        p = os.path.dirname(p)
    return shutil.disk_usage(p).free // (1 << 20)


# ---------------------------------------------------------------------------
# the command
# ---------------------------------------------------------------------------

def add_arguments(p):
    p.add_argument("--scope", choices=sorted(SCOPES), default="hero",
                   help="hero: Kratos and his weapons (default); quick: every texture up to 512 a side; full: up to 1024")
    p.add_argument("--get-tools", action="store_true",
                   help="download what is missing (it says what, from where and how big without this)")
    p.add_argument("--check", action="store_true",
                   help="time the graphics card and say about how long each scope takes and how big it gets; make nothing")
    p.add_argument("--mod", help="the mod's folder to write (default: HD textures in the mods folder)")
    p.add_argument("--game", help="the game's PS3_GAME folder (default: the one the game plays)")
    p.add_argument("--updates", help="the game's updates' USRDIR (default: the ones the game plays)")
    p.add_argument("--tools", help="where the tools are kept (default: hd-tools beside the settings)")
    p.add_argument("--work", help="where it works (default: hd-work beside the settings; removed at the end)")
    p.add_argument("--jobs", type=int, default=max(1, min(6, (os.cpu_count() or 2) // 2)),
                   help="processes at once (default half the CPU's threads, at most 6)")
    p.add_argument("--tile", type=int, default=0,
                   help="the upscaler's tile, 32 or more (default: by the card's memory); smaller for a card that runs out")
    p.add_argument("--progress", action="store_true", help="say how far it is in the launcher's form")


def cmd_hd(args):
    say = Say(args.progress)
    try:
        code = run(args, say)
    except KeyboardInterrupt:
        say.line("stopped: what is made stays, and the same command goes on from there")
        return EXIT_STOPPED
    except (mt.ModError, OSError, mt.gt.TextError) as e:
        if args.progress:
            say.line("@error %s" % str(e).replace("\n", " "))
        raise
    if code == 0 and args.progress:
        say.line("@done")
    return code


def run(args, say):
    if args.tile and args.tile < 32:
        raise mt.ModError("--tile is 32 or more")
    tools = Tools(args.tools or os.path.join(data_folder(), "hd-tools"))
    work = os.path.abspath(args.work or os.path.join(data_folder(), "hd-work"))
    if os.path.isdir(work) and not os.path.isfile(os.path.join(work, "hd-work.txt")) and os.listdir(work):
        raise mt.ModError("%s holds something else: name an empty folder with --work" % work)
    low_priority()

    missing = tools.missing()
    if missing and not args.get_tools:
        say.line("To make HD textures this needs, once:")
        for i in missing:
            say.line("  %-36s %5.1f MB   from %s" % (i["name"], i["size"] / 1048576.0, i["from"]))
        say.line("With --get-tools it downloads them into %s" % tools.folder)
        if args.progress:
            say.line("@missing %d" % sum(i["size"] for i in missing))
        return EXIT_NO_TOOLS
    if missing:
        tools.fetch(missing, say)
        if tools.missing():
            raise mt.ModError("what was downloaded into %s does not work here" % tools.folder)
    mt.imaging()

    os.makedirs(work, exist_ok=True)
    stopped = os.path.isdir(os.path.join(work, "read"))     # a run that goes on later: --check leaves it be
    if not (args.check and stopped):
        with open(os.path.join(work, "hd-work.txt"), "w", encoding="ascii") as f:
            f.write("Ascension-R's modtools hd works here; the folder can be deleted.\n%s\n" % args.scope)
    if args.check:
        say.at(40, None, "Timing the graphics card")
        rate, found = measure(Upscaler(tools, args.tile, say), work), []
        for s in ("hero", "quick", "full"):
            c = SCOPES[s]
            secs = OVERHEAD * rate * (c["texels"] + NORMAL_COST * c["normals"]) + c["read"]
            found.append("%s %d %d\n" % (s, secs, c["mb"]))
            say.line("  %-6s about %s, %.1f GB" % (s, span(secs), c["mb"] / 1024.0))
        # The launcher shows these; the tools are whole and work here when the file is there.
        with open(os.path.join(tools.folder, ESTIMATE + ".part"), "w", encoding="ascii", newline="\n") as f:
            f.writelines(found)
        os.replace(os.path.join(tools.folder, ESTIMATE + ".part"), os.path.join(tools.folder, ESTIMATE))
        if not stopped:
            shutil.rmtree(work, ignore_errors=True)
        return 0

    game, updates = mt.game_and_updates(args)
    disc = os.path.join(game, "USRDIR") if os.path.isdir(os.path.join(game, "USRDIR")) else game
    if not os.path.isdir(disc) or not any(f.upper().endswith(".PSARC") for f in os.listdir(disc)):
        raise mt.ModError("no game's archives in %s (--game: the game's PS3_GAME folder)" % disc)
    mod = os.path.abspath(args.mod or os.path.join(mods_folder(), "HD textures"))
    have = sum(e.stat().st_size for e in os.scandir(os.path.join(mod, "textures")))\
        if os.path.isdir(os.path.join(mod, "textures")) else 0
    for path, need in ((mod, SCOPES[args.scope]["mb"] - have // (1 << 20)), (work, WORK_MB)):
        if os.path.splitdrive(mod)[0].lower() == os.path.splitdrive(work)[0].lower():
            need = max(0, SCOPES[args.scope]["mb"] - have // (1 << 20)) + WORK_MB
        if free_mb(path) < need + 1024:
            raise mt.ModError("not enough room on %s (about %.1f GB are needed and %.1f GB are free)" % (
                os.path.splitdrive(path)[0] or path, (need + 1024) / 1024.0, free_mb(path) / 1024.0))

    dump = read_textures(disc, updates, args.scope, os.path.join(work, "read"), args.jobs, say)
    with ProcessPoolExecutor(args.jobs, initializer=_worker, initargs=(list(sys.path),)) as pool:
        try:
            jobs = sort_textures(dump, pool, say)
            n, had, aliases, size, took = make(jobs, Upscaler(tools, args.tile, say), mod, work, pool, say)
        except BaseException:
            pool.shutdown(wait=True, cancel_futures=True)
            raise
    note_made(mod, args.scope)
    shutil.rmtree(work, ignore_errors=True)
    say.at(1000, 0, "Done")
    say.line("%d textures made in %s (%d were there), %d more take one of them; %.0f MB new in %s" % (
        n, span(took), had, aliases, size / 1048576.0, mod))
    return 0
