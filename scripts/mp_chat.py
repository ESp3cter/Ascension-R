"""Chat between the players on Auto (docs/notes/2026-12-30-chat.md): what a player's node (mp_p2p.py) says and takes.

There is no server: a message goes from the writer's node to every node that said in its hello that it takes chat, by
the way the two talk anyhow, and each says it has it; to one that did not it goes again a few times. Nobody hears what
was written before they came.

A node's id is made up anew at each start and a name is only claimed, so a message is signed: the writer has a key of
their own (chat-key.txt, Ed25519), and what is signed names their node, so that nobody else can send it on as theirs.
The key is what a player blocks. A name seen with another key than before is marked.

A message is for everyone, or for the players of the match its writer is in; what it is for is signed as well.

Files, in the settings' online folder:
    chat-out\\<n>.txt    the launcher's and the game's: a message to send, UTF-8; taken in the order of their names.
                        <n>.match.txt: for our match only
    chat.txt            the node's: "on\\t<how many can read>\\t<how many of our match, "" out of one>", then a line a
                        message, the oldest first: "msg\\t<n>\\t<time>\\t<key, or me>\\t<marks>\\t<reached>\\t<name>\\t<text>",
                        marks: "other", the name had another key; "match", said in our match; both with a comma
    chat-blocked.txt    the launcher's: "<key>\\t<name>" of each player blocked
    chat-names.json     the names seen, each with its key
"""
import hashlib
import json
import os
import re
import time
import unicodedata

# -- Ed25519 (RFC 8032) ----------------------------------------------------------------------------------------------
# The Kit's Python has no library that signs. In plain Python a signature or a check takes some milliseconds; there are
# a few a minute, and more than VERIFY_RATE a second are not looked at. A key is worth a name in a chat, no more.

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
ROOT = pow(2, (P - 1) // 4, P)
ZERO = (0, 1, 1, 0)


def _add(p, q):
    a, b = (p[1] - p[0]) * (q[1] - q[0]) % P, (p[1] + p[0]) * (q[1] + q[0]) % P
    c, d = 2 * p[3] * q[3] * D % P, 2 * p[2] * q[2] % P
    e, f, g, h = b - a, d - c, d + c, b + a
    return e * f % P, g * h % P, f * g % P, e * h % P


def _mul(n, p):
    out = ZERO
    while n:
        if n & 1:
            out = _add(out, p)
        p = _add(p, p)
        n >>= 1
    return out


def _same(p, q):
    return (p[0] * q[2] - q[0] * p[2]) % P == 0 and (p[1] * q[2] - q[1] * p[2]) % P == 0


def _x_of(y, odd):
    if y >= P:
        return None
    xx = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    if xx == 0:
        return None if odd else 0
    x = pow(xx, (P + 3) // 8, P)
    if (x * x - xx) % P:
        x = x * ROOT % P
    if (x * x - xx) % P:
        return None
    return P - x if x & 1 != odd else x


_y = 4 * pow(5, P - 2, P) % P
BASE = (_x_of(_y, 0), _y, 1, _x_of(_y, 0) * _y % P)


def _pack(p):
    z = pow(p[2], P - 2, P)
    x, y = p[0] * z % P, p[1] * z % P
    return (y | (x & 1) << 255).to_bytes(32, "little")


def _unpack(b):
    y = int.from_bytes(b, "little")
    x = _x_of(y & (1 << 255) - 1, y >> 255)
    return None if x is None else (x, y & (1 << 255) - 1, 1, x * (y & (1 << 255) - 1) % P)


def _hash(*parts):
    return int.from_bytes(hashlib.sha512(b"".join(parts)).digest(), "little")


class Key:
    """A player's key, of 32 random bytes."""

    def __init__(self, seed):
        h = hashlib.sha512(seed).digest()
        self.a = int.from_bytes(h[:32], "little") & (1 << 254) - 8 | 1 << 254
        self.prefix = h[32:]
        self.public = _pack(_mul(self.a, BASE))

    def sign(self, data):
        r = _hash(self.prefix, data) % L
        big_r = _pack(_mul(r, BASE))
        s = (r + _hash(big_r, self.public, data) % L * self.a) % L
        return big_r + s.to_bytes(32, "little")


def verify(public, data, sig):
    if len(public) != 32 or len(sig) != 64:
        return False
    a, r = _unpack(public), _unpack(sig[:32])
    s = int.from_bytes(sig[32:], "little")
    if a is None or r is None or s >= L or _same(_mul(8, a), ZERO):     # that last: a key that signs anything
        return False
    return _same(_mul(s, BASE), _add(r, _mul(_hash(sig[:32], public, data) % L, a)))


# -- what is said ----------------------------------------------------------------------------------------------------

TEXT_MAX, BYTES_MAX = 200, 600          # UTF-16 units as the launcher's box counts them, and UTF-8: one datagram holds it
KEEP, KEEP_FOR = 100, 86400             # messages kept, and for how long
AGAIN = (1.5, 3.0, 6.0)                 # to a node that has not said it has it, after these
SAY_RATE, SAY_BURST = 0.5, 5            # messages a second of our own; the rest wait
HEAR_RATE, HEAR_BURST = 0.75, 8         # and of another player's: more are dropped
VERIFY_RATE, VERIFY_BURST = 10, 40      # signatures looked at, of all players together
WAITING_MAX = 10
SEEN_MAX = 2000
NAMES_MAX, NAME_FOR = 500, 30 * 86400   # a name is its key's until that was not seen for so long
KEY_LEN = 32                            # hex digits of a key in the files: 128 bits of it
NAME = re.compile("[A-Za-z][A-Za-z0-9_-]{2,15}")


def clean(text):
    """What is shown of a message: one line, without what turns the direction, hides or piles up on a letter."""
    out, marks = [], 0
    for c in unicodedata.normalize("NFC", text):
        cat = unicodedata.category(c)
        if cat in ("Zs", "Zl", "Zp") or c in "\t\r\n":
            c = " "
        elif cat[0] == "C" and c not in "\u200c\u200d":     # these two join letters and emoji
            continue
        marks = marks + 1 if cat in ("Mn", "Me") else 0
        if marks <= 3:
            out.append(c)
    s = " ".join("".join(out).split())
    while len(s.encode("utf-16-le")) > 2 * TEXT_MAX or len(s.encode("utf-8")) > BYTES_MAX:
        s = s[:-1]
    return s if any(unicodedata.category(c)[0] not in "MCZ" for c in s) else ""


def signed(node, name, seq, text, match=False):
    return b"\n".join((b"ascension-r chat 1", b"match" if match else b"all", node.encode(), name.encode(), b"%d" % seq,
                       text.encode("utf-8")))


class Chat:
    """A node's chat. The node calls tick four times a second, and hears for what comes in."""

    def __init__(self, node, folder, bucket):
        self.node, self.folder, self.log = node, folder, node.log
        self.key = self.read_key()
        self.said = bucket(SAY_RATE, SAY_BURST)
        self.heard = bucket(HEAR_RATE, HEAR_BURST)
        self.checked = bucket(VERIFY_RATE, VERIFY_BURST)
        self.seen = {}                  # (key, node, seq) -> True, the oldest first
        self.out = []                   # ours on their way: [message, row, {node id: tries}, when to look again]
        self.seq = int(time.time() * 1000)
        self.blocked, self.blocked_at = set(), None
        self.written = None
        self.names = self.read_names()
        self.rows = self.read_rows()
        self.number = max([r["n"] for r in self.rows], default=0)
        for f in self.waiting():        # written while no node was there to take it
            self.remove(f)

    # -- files ------------------------------------------------------------------------------------------------------

    def path(self, name):
        return os.path.join(self.folder, name)

    def write(self, name, text):
        try:
            with open(self.path(name + ".new"), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            os.replace(self.path(name + ".new"), self.path(name))
            return True
        except OSError:
            return False

    @staticmethod
    def remove(f):
        try:
            os.remove(f)
        except OSError:
            pass

    def read_key(self):
        try:
            with open(self.path("chat-key.txt"), encoding="ascii") as f:
                seed = bytes.fromhex(f.read(80).strip())
            if len(seed) == 32:
                return Key(seed)
        except (OSError, ValueError):
            pass
        seed = os.urandom(32)
        if not self.write("chat-key.txt", seed.hex() + "\n"):
            self.log("chat: chat-key.txt could not be written: this key is for this start only")
        return Key(seed)

    def read_names(self):
        try:
            with open(self.path("chat-names.json"), encoding="utf-8") as f:
                rows = json.load(f)
            return {str(k): (str(v[0]), float(v[1])) for k, v in list(rows.items())[:NAMES_MAX]}
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
            return {}

    def read_rows(self):
        rows = []
        try:
            with open(self.path("chat.txt"), encoding="utf-8") as f:
                for line in f:
                    t = line.rstrip("\n").split("\t")
                    if t[0] == "msg" and len(t) == 8 and time.time() - KEEP_FOR < int(t[2]) < time.time() + 3600:
                        rows.append({"n": int(t[1]), "at": int(t[2]), "who": t[3], "marks": t[4], "got": int(t[5]),
                                     "name": t[6], "text": t[7]})
        except (OSError, ValueError):
            pass
        return rows[-KEEP:]

    def read_blocked(self):
        try:
            at = os.stat(self.path("chat-blocked.txt")).st_mtime_ns
        except OSError:
            at = None
        if at != self.blocked_at:
            try:
                with open(self.path("chat-blocked.txt"), encoding="utf-8") as f:
                    self.blocked = {line.split("\t")[0].strip() for line in f}
                self.blocked_at = at
            except (OSError, ValueError):
                if at is None:
                    self.blocked, self.blocked_at = set(), None

    def waiting(self):
        try:
            return [os.path.join(self.path("chat-out"), f) for f in sorted(os.listdir(self.path("chat-out")))
                    if f.endswith(".txt")]
        except OSError:
            return []

    # -- sending ----------------------------------------------------------------------------------------------------

    def readers(self):
        return [p for p in self.node.peers.values() if p.chat and p.spoke and p.name != "community"]

    def match(self):
        """The readers who are in our match, or in the lobby with us before the next one; None when we are in none."""
        node = self.node
        if not node.world or not (node.playing or any(node.plays_with(p) for p in node.peers.values())):
            return None
        return [p for p in self.readers() if node.plays_with(p)]

    def tick(self, now):
        self.read_blocked()
        files = self.waiting()
        for f in files[WAITING_MAX:]:
            self.remove(f)
        for f in files[:WAITING_MAX]:
            if not self.said.take("us", 1):
                break
            try:
                with open(f, "rb") as h:
                    text = clean(h.read(4 * BYTES_MAX).decode("utf-8", "ignore"))
            except OSError:
                continue                # still being written: the next time
            self.remove(f)
            if text:
                self.say(text, now, f.endswith(".match.txt"))
        for o in list(self.out):
            if now >= o[3]:
                self.send(o, now)
        self.show()

    def say(self, text, now, match=False):
        self.seq += 1
        name, k = self.node.name, self.key
        m = {"t": "chat", "k": self.node.b64(k.public), "n": name, "s": self.seq, "x": self.node.b64(text.encode("utf-8")),
             "g": self.node.b64(k.sign(signed(self.node.id, name, self.seq, text, match)))}
        if match:
            m["w"] = "match"            # and once we have left it, nobody's
        row = self.keep("me", "match" if match else "", name, text)
        o = [m, row, {p.id: 0 for p in ((self.match() or []) if match else self.readers())}, now]
        self.out.append(o)
        self.send(o, now)

    def send(self, o, now):
        m, _, to, _ = o
        tries = 0
        for nid in list(to):
            p = self.node.peers.get(nid)
            if p is None or to[nid] > len(AGAIN):
                del to[nid]
                continue
            self.node.send_to(p, **m)
            to[nid] += 1
            tries = to[nid]
        if to:
            o[3] = now + AGAIN[min(tries, len(AGAIN)) - 1]
        elif o in self.out:
            self.out.remove(o)

    def has_it(self, p, m):
        """Node p has our message."""
        for o in list(self.out):
            if o[0]["s"] == m.get("s") and p.id in o[2]:
                del o[2][p.id]
                o[1]["got"] += 1
                if not o[2]:
                    self.out.remove(o)

    # -- hearing ----------------------------------------------------------------------------------------------------

    def hear(self, p, m):
        """A message from node p. Nothing in it is taken before its signature is good."""
        seq, name, match = m["s"], m["n"], m.get("w") == "match"
        if match and not self.node.plays_with(p):
            return                      # not told that we have it: we may still be on our way into that match
        key, sig, raw = (self.node.unb64(m["k"], 32), self.node.unb64(m["g"], 64), self.node.unb64(m["x"]))
        if not isinstance(seq, int) or isinstance(seq, bool) or not 0 <= seq < 1 << 63 or not isinstance(name, str) or \
                not NAME.fullmatch(name) or None in (key, sig, raw) or len(raw) > BYTES_MAX:
            return
        at = (key, p.id, seq)
        if at not in self.seen:
            if not self.heard.take(p.id, 1) or not self.checked.take("all", 1):
                return
            try:
                text = raw.decode("utf-8")
            except ValueError:
                return
            if not verify(key, signed(p.id, name, seq, text, match), sig):
                self.log("chat: node %s: a message whose signature is not good" % p.id[:8])
                return
            self.seen[at] = True
            if len(self.seen) > SEEN_MAX:
                del self.seen[next(iter(self.seen))]
            who, text = key.hex()[:KEY_LEN], clean(text)
            if text and who not in self.blocked:
                self.keep(who, ",".join(filter(None, (self.known(name, who), "match" if match else ""))), name, text)
        self.node.send_to(p, t="chatok", s=seq)     # one who is blocked is not told

    def known(self, name, who):
        """"other" when the name was another key's until now. Our own name is ours."""
        now, low = time.time(), name.lower()
        if low == self.node.name.lower():
            return "other"
        had = self.names.get(low)
        if had is not None and had[0] != who and now - NAME_FOR < had[1]:
            return "other"
        if had is None or had[0] != who or now - had[1] > 3600:
            self.names[low] = (who, now)
            while len(self.names) > NAMES_MAX:
                del self.names[min(self.names, key=lambda k: self.names[k][1])]
            self.write("chat-names.json", json.dumps(self.names))
        return ""

    # -- the list ---------------------------------------------------------------------------------------------------

    def keep(self, who, marks, name, text):
        self.number += 1
        row = {"n": self.number, "at": int(time.time()), "who": who, "marks": marks, "got": 0, "name": name, "text": text}
        self.rows = (self.rows + [row])[-KEEP:]
        return row

    def show(self):
        old = time.time() - KEEP_FOR
        self.rows = [r for r in self.rows if r["at"] > old]
        match = self.match()
        text = "on\t%d\t%s\n" % (len(self.readers()), "" if match is None else len(match)) + "".join(
            "msg\t%(n)d\t%(at)d\t%(who)s\t%(marks)s\t%(got)d\t%(name)s\t%(text)s\n" % r for r in self.rows
            if r["who"] not in self.blocked)
        if text != self.written and self.write("chat.txt", text):
            self.written = text
