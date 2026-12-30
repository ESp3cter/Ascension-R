"""Chat between the players on Auto (docs/notes/2026-12-30-chat.md): what a player's node (mp_p2p.py) says and takes.

There is no server: a message goes from the writer's node to every node that said in its hello that it takes chat, by
the way the two talk anyhow, and each says it has it; to one that did not it goes again a few times. Nobody hears what
was written before they came.

A node's id is made up anew at each start and a name is only claimed, so a message is signed: the writer has a key of
their own (chat-key.txt, Ed25519), and what is signed names their node, so that nobody else can send it on as theirs.
The key is what a player blocks. A name seen with another key than before is marked.

A message is for everyone, or for the players of the match its writer is in; what it is for is signed as well.

Or it is private, for one player: then only the two can read it, not the community node it goes through either. Each
node makes a pair of keys at its start (X25519) and says the public one signed with the player's key ("chatkey", to a
node that asked with "chatwho"). The two have a secret from them, and each way a key from that, which closes the messages
(ChaCha20-Poly1305, with the number of the message and the two nodes' ids beside it). When the nodes are gone nobody can
open what was sent. Who writes to whom, when, and about how much is seen by the node between.

That node could still say it is the other player to each of the two, with a key of its own, the first time they meet.
So the two have a code from both keys: when they read the same one to each other elsewhere, nobody is between them.

Files, in the settings' online folder:
    chat-out\\<n>.txt    the launcher's and the game's: a message to send, UTF-8; taken in the order of their names.
                        <n>.match.txt: for our match only; <n>.to-<key>.txt: private, for that player
    chat.txt            the node's: "on\\t<how many can read>\\t<how many of our match, "" out of one>", then a line a
                        message, the oldest first: "msg\\t<n>\\t<time>\\t<key, or me>\\t<marks>\\t<reached>\\t<name>\\t<text>",
                        marks: "other", the name had another key; "match", said in our match; both with a comma.
                        "pm\\t..." the same for a private one: key and name are the other player's, "out" marks ours.
                        "who\\t<key>\\t<other, or nothing>\\t<code>\\t<name>": online, and can be written to privately
    chat-blocked.txt    the launcher's: "<key>\\t<name>" of each player blocked
    chat-names.json     the names seen, each with its key
"""
import hashlib
import json
import os
import re
import time
import unicodedata

from mp_crypt import Box, Key, close, expand, open_it, verify, x25519

# -- what is said ----------------------------------------------------------------------------------------------------

TEXT_MAX, BYTES_MAX = 200, 600          # UTF-16 units as the launcher's box counts them, and UTF-8: one datagram holds it
KEEP, KEEP_FOR = 100, 86400             # messages kept, and for how long
AGAIN = (1.5, 3.0, 6.0)                 # to a node that has not said it has it, after these
SAY_RATE, SAY_BURST = 0.5, 5            # messages a second of our own; the rest wait
HEAR_RATE, HEAR_BURST = 0.75, 8         # and of another player's: more are dropped
VERIFY_RATE, VERIFY_BURST = 10, 40      # signatures looked at, of all players together
ASK_AGAIN = (0.0, 2.0, 5.0, 15.0, 60.0) # a node is asked for its keys, and again after these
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


def key_signed(node, name, box):
    return b"\n".join((b"ascension-r key 1", node.encode(), name.encode(), box))


def code_of(a, b):
    """The same for both players: three groups of digits."""
    n = int.from_bytes(hashlib.sha256(b"ascension-r code 1" + min(a, b) + max(a, b)).digest(), "big") % 10 ** 15
    return " ".join(("%015d" % n)[i:i + 5] for i in (0, 5, 10))


class Who:
    """A player who can be written to: the keys their node said, and what closes the messages each way."""

    def __init__(self, chat, node, public, box, name, other):
        self.public, self.box, self.name, self.other = public, box, name, other
        self.key = public.hex()[:KEY_LEN]
        self.code = code_of(chat.key.public, public)
        secret = x25519(chat.box.secret, box)
        ours = (chat.node.id.encode(), chat.key.public, chat.box.public)
        theirs = (node.encode(), public, box)
        self.out = secret and expand(secret, b"|".join(ours + theirs))
        self.come = secret and expand(secret, b"|".join(theirs + ours))


class Chat:
    """A node's chat. The node calls tick four times a second, and hears for what comes in."""

    def __init__(self, node, folder, bucket, private=True):
        self.node, self.folder, self.log = node, folder, node.log
        self.key = self.read_key()
        self.private = private          # private messages are taken, and can be written
        self.box = Box()
        self.box_said = None            # our keys as they are said, once somebody asked
        self.told = bucket(0.5, 3)      # answers to a node's asking
        self.who = {}                   # node id -> Who, or None for one that takes no private messages
        self.asked = {}                 # node id -> [how often, when next]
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
                    if t[0] in ("msg", "pm") and len(t) == 8 and time.time() - KEEP_FOR < int(t[2]) < time.time() + 3600:
                        rows.append({"kind": t[0], "n": int(t[1]), "at": int(t[2]), "who": t[3], "marks": t[4], "got": int(t[5]),
                                     "name": t[6], "text": t[7]})
        except (OSError, ValueError):
            pass
        return self.newest(rows)

    @staticmethod
    def newest(rows):
        """The last of the open ones and of the private ones: many of the first do not push out the others."""
        for kind in ("msg", "pm"):
            for r in [r for r in rows if r["kind"] == kind][:-KEEP]:
                rows.remove(r)
        return rows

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
                to = re.search(r"\.to-([0-9a-f]{%d})\.txt$" % KEY_LEN, f)
                if to:
                    self.say_to(to.group(1), text, now)
                else:
                    self.say(text, now, f.endswith(".match.txt"))
        for o in list(self.out):
            if now >= o[3]:
                self.send(o, now)
        self.ask(now)
        self.show()

    def say(self, text, now, match=False):
        self.seq += 1
        name, k = self.node.name, self.key
        m = {"t": "chat", "k": self.node.b64(k.public), "n": name, "s": self.seq, "x": self.node.b64(text.encode("utf-8")),
             "g": self.node.b64(k.sign(signed(self.node.id, name, self.seq, text, match)))}
        if match:
            m["w"] = "match"            # and once we have left it, nobody's
        row = self.keep("me", "match" if match else "", name, text)
        o = [m, row, {p.id: 0 for p in ((self.match() or []) if match else self.readers())}, now, None]
        self.out.append(o)
        self.send(o, now)

    # -- private ----------------------------------------------------------------------------------------------------

    def ask(self, now):
        """Asks who the others are, of each that takes chat, until it said so."""
        if not self.private:
            return
        for nid in [i for i in self.asked if i not in self.node.peers]:
            del self.asked[nid]
            self.who.pop(nid, None)
        for p in self.readers():
            if p.id in self.who:
                continue
            a = self.asked.setdefault(p.id, [0, now])
            if now >= a[1]:
                a[0] += 1
                a[1] = now + ASK_AGAIN[min(a[0], len(ASK_AGAIN) - 1)]
                self.node.send_to(p, t="chatwho")

    def tell(self, p):
        """Node p asked for our keys."""
        if not self.told.take(p.id, 1):
            return
        if not self.private:
            self.node.send_to(p, t="chatkey")
            return
        if self.box_said is None:
            name, box = self.node.name, self.box.public
            self.box_said = {"k": self.node.b64(self.key.public), "b": self.node.b64(box), "n": name,
                             "g": self.node.b64(self.key.sign(key_signed(self.node.id, name, box)))}
        self.node.send_to(p, t="chatkey", **self.box_said)

    def met(self, p, m):
        """Node p's keys, or that it has none for us. The first it says stay until it is gone."""
        if p.id in self.who or p.id not in self.asked:
            return
        if "k" not in m:
            self.who[p.id] = None
            return
        key, box, sig, name = self.node.unb64(m["k"], 32), self.node.unb64(m["b"], 32), self.node.unb64(m["g"], 64), m["n"]
        if None in (key, box, sig) or not isinstance(name, str) or not NAME.fullmatch(name) or key == self.key.public or \
                not self.checked.take("all", 1):
            return
        if not verify(key, key_signed(p.id, name, box), sig):
            self.log("chat: node %s: a key whose signature is not good" % p.id[:8])
            return
        w = Who(self, p.id, key, box, name, self.known(name, key.hex()[:KEY_LEN]))
        self.who[p.id] = w if w.out else None

    def here(self):
        """node id -> Who of the players who can be written to now."""
        return {p.id: self.who[p.id] for p in self.readers() if self.who.get(p.id)}

    @staticmethod
    def beside(a, b, seq):
        return b"%s>%s %d" % (a.encode(), b.encode(), seq)

    def say_to(self, who, text, now):
        """A private message. To one who is not there it goes to nobody, and the row says so."""
        self.seq += 1
        there = {nid: w for nid, w in self.here().items() if w.key == who} if self.private else {}
        name = next((w.name for w in there.values()), None) or \
            next((r["name"] for r in reversed(self.rows) if r["who"] == who), "?")
        raw = text.encode("utf-8")
        raw += bytes(-len(raw) % 64)                    # its length in steps, not to the letter
        each = {nid: {"t": "chatpm", "s": self.seq, "x": self.node.b64(
            close(w.out, self.seq.to_bytes(12, "little"), raw, self.beside(self.node.id, nid, self.seq)))}
            for nid, w in there.items()}
        o = [{"s": self.seq}, self.keep(who, "out", name, text, "pm"), {nid: 0 for nid in each}, now, each]
        self.out.append(o)
        self.send(o, now)

    def hear_private(self, p, m):
        w, seq, raw = self.who.get(p.id), m["s"], self.node.unb64(m["x"])
        if w is None or not self.private:
            return                      # it says it again; we ask who it is meanwhile
        if not isinstance(seq, int) or isinstance(seq, bool) or not 0 <= seq < 1 << 63 or raw is None or \
                len(raw) > BYTES_MAX + 64 + 16:
            return
        at = ("pm", p.id, seq)
        if at not in self.seen:
            if not self.heard.take(p.id, 1) or not self.checked.take("all", 1):
                return
            raw = open_it(w.come, seq.to_bytes(12, "little"), raw, self.beside(p.id, self.node.id, seq))
            if raw is None:
                self.log("chat: node %s: a private message that does not open" % p.id[:8])
                return
            self.saw(at)
            text = clean(raw.decode("utf-8", "ignore"))
            if text and w.key not in self.blocked:
                self.keep(w.key, w.other, w.name, text, "pm")
        self.node.send_to(p, t="chatok", s=seq)

    def send(self, o, now):
        m, _, to, _, each = o
        tries = 0
        for nid in list(to):
            p = self.node.peers.get(nid)
            if p is None or to[nid] > len(AGAIN):
                del to[nid]
                continue
            self.node.send_to(p, **(each[nid] if each else m))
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
            self.saw(at)
            who, text = key.hex()[:KEY_LEN], clean(text)
            if text and who not in self.blocked:
                self.keep(who, ",".join(filter(None, (self.known(name, who), "match" if match else ""))), name, text)
        self.node.send_to(p, t="chatok", s=seq)     # one who is blocked is not told

    def saw(self, at):
        self.seen[at] = True
        if len(self.seen) > SEEN_MAX:
            del self.seen[next(iter(self.seen))]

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

    def keep(self, who, marks, name, text, kind="msg"):
        self.number += 1
        row = {"kind": kind, "n": self.number, "at": int(time.time()), "who": who, "marks": marks, "got": 0, "name": name, "text": text}
        self.rows = self.newest(self.rows + [row])
        return row

    def show(self):
        old = time.time() - KEEP_FOR
        self.rows = [r for r in self.rows if r["at"] > old]
        match = self.match()
        text = "on\t%d\t%s\n" % (len(self.readers()), "" if match is None else len(match)) + "".join(
            "who\t%s\t%s\t%s\t%s\n" % w for w in sorted({(w.key, w.other, w.code, w.name) for w in self.here().values()
                                                       if w.key not in self.blocked}, key=lambda w: w[3].lower())) + "".join(
            "%(kind)s\t%(n)d\t%(at)d\t%(who)s\t%(marks)s\t%(got)d\t%(name)s\t%(text)s\n" % r for r in self.rows
            if r["who"] not in self.blocked)
        if text != self.written and self.write("chat.txt", text):
            self.written = text
