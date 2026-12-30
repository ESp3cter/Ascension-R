#!/usr/bin/env python3
"""scripts/mp_chat.py, the chat between the players' nodes (docs/notes/2026-12-30-chat.md).

Nodes on 127.0.0.1 with a folder each, as the launcher has them: a message put into chat-out is in every other
player's chat.txt, straight, through a community node and with datagrams lost; a forged one, one sent on by another
node, a flood and a blocked player's are not; no message is in a log.

Usage:
    python tests/test_mp_chat.py
"""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "ps3recomp" / "tools"))
import mp_chat  # noqa: E402
import mp_crypt  # noqa: E402
import mp_p2p  # noqa: E402


class Signatures(unittest.TestCase):
    def test_the_standards_examples(self):
        """RFC 8032, 7.1: tests 1 to 3."""
        for seed, public, data, sig in (
                ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
                 "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
                 "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595"
                 "bbe24655141438e7a100b"),
                ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
                 "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
                 "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb43"
                 "02aeeb00d291612bb0c00"),
                ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
                 "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
                 "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716"
                 "ed28dc027beceea1ec40a")):
            k, data, sig = mp_chat.Key(bytes.fromhex(seed)), bytes.fromhex(data), bytes.fromhex(sig)
            self.assertEqual(k.public.hex(), public)
            self.assertEqual(k.sign(data), sig)
            self.assertTrue(mp_chat.verify(k.public, data, sig))
            self.assertFalse(mp_chat.verify(k.public, data + b"x", sig))
            self.assertFalse(mp_chat.verify(k.public, data, sig[:63] + bytes([sig[63] ^ 1])))
            more = int.from_bytes(sig[32:], "little") + mp_crypt.L          # the same number told another way
            self.assertFalse(mp_chat.verify(k.public, data, sig[:32] + more.to_bytes(32, "little")))

    def test_a_key_that_signs_anything_is_none(self):
        one = (1).to_bytes(32, "little")
        self.assertFalse(mp_chat.verify(one, b"anything", one + bytes(32)))
        self.assertFalse(mp_chat.verify(b"\xff" * 32, b"anything", one + bytes(32)))
        self.assertFalse(mp_chat.verify(b"", b"", b""))


class Closed(unittest.TestCase):
    def test_the_standards_examples(self):
        """RFC 7748, 5.2 and 6.1; RFC 8439, 2.8.2."""
        h = bytes.fromhex
        self.assertEqual(mp_crypt.x25519(h("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4"),
                                         h("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c")).hex(),
                         "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552")
        a = mp_crypt.Box(h("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a"))
        b = mp_crypt.Box(h("5dab087e624a8a4b79e17f8b83800ee66f3bb1292618b6fd1c2f8b27ff88e0eb"))
        self.assertEqual(a.public.hex(), "8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a98eaa9b4e6a")
        self.assertEqual(b.public.hex(), "de9edb7d7b7dc1b4d35b61c2ece435373f8343c85b78674dadfc7e146f882b4f")
        both = "4a5d9d5ba4ce2de1728e3bf480350f25e07e21c947d19e3376f09b3c1e161742"
        self.assertEqual(mp_crypt.x25519(a.secret, b.public).hex(), both)
        self.assertEqual(mp_crypt.x25519(b.secret, a.public).hex(), both)
        self.assertIsNone(mp_crypt.x25519(a.secret, bytes(32)))             # the same with everybody
        key, nonce, beside = bytes(range(0x80, 0xA0)), h("070000004041424344454647"), h("50515253c0c1c2c3c4c5c6c7")
        text = (b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen "
                b"would be it.")
        data = mp_crypt.close(key, nonce, text, beside)
        self.assertEqual(data[:16].hex(), "d31a8d34648e60db7b86afbc53ef7ec2")
        self.assertEqual(data[-16:].hex(), "1ae10b594f09e26a7e902ecbd0600691")
        self.assertEqual(mp_crypt.open_it(key, nonce, data, beside), text)
        for bad in ((key, nonce, data[:5] + bytes([data[5] ^ 1]) + data[6:], beside), (key, nonce, data[:-1], beside),
                    (key, nonce, data, beside + b"x"), (key, bytes(12), data, beside), (bytes(32), nonce, data, beside),
                    (key, nonce, b"", beside)):
            self.assertIsNone(mp_crypt.open_it(*bad))


class Texts(unittest.TestCase):
    def test_what_is_shown(self):
        c = mp_chat.clean
        self.assertEqual(c("  hello \t\r\n there  "), "hello there")
        self.assertEqual(c("Привет, 你好, ¿qué tal? مرحبا"), "Привет, 你好, ¿qué tal? مرحبا")
        self.assertEqual(c("a\u202eb\u2066c\u200bd\x00e\x1b[1mf"), "abcde[1mf")        # turned, hidden, control
        self.assertEqual(c("e" + "\u0301" * 40), "\u00e9" + "\u0301" * 3)              # piled up
        self.assertEqual(c("\u200d \u0301\u200c"), "")                                 # nothing to be seen
        self.assertEqual(c("x" * 500), "x" * 200)
        self.assertEqual(len(c("你" * 500)), 200)
        self.assertEqual(len(c("\U0001f600" * 500)), 100)
        for s in ("x" * 500, "你" * 500, "\U0001f600" * 500):
            self.assertLessEqual(len(c(s).encode()), mp_chat.BYTES_MAX)


class Chat(unittest.TestCase):
    def setUp(self):
        self.lines = []
        self.dirs = {}

    def node(self, name, chat=True, folder=None, **kw):
        d = folder or tempfile.TemporaryDirectory()
        if folder is None:
            self.addCleanup(d.cleanup)
        kw = dict(dict(node_port=0, lan=False, dht=False), **kw)
        n = mp_p2p.Node(name, self.lines.append, chat_dir=d.name if chat else None, **kw)
        r = mp_p2p.Running(n, sam_port=0, geo_port=0, sig_port=0)
        r.stopped = False

        def stop():
            if not r.stopped:
                r.stopped = True
                r.stop()
        r.end = stop
        self.addCleanup(stop)
        self.dirs[name] = d
        return r

    def wait(self, what, seconds=8.0):
        end = time.time() + seconds
        while time.time() < end:
            if what():
                return True
            time.sleep(0.05)
        return bool(what())

    def link(self, *nodes):
        for a in nodes:
            for b in nodes:
                if a is not b:
                    a.call(a.node.contact, ("127.0.0.1", b.ports[3]))
        self.assertTrue(self.wait(lambda: all(
            sum(p.spoke for p in n.call(lambda n=n: list(n.node.peers.values()))) == len(nodes) - 1 for n in nodes)))

    def say(self, name, text, match=False, to=None, n=[0]):
        out = Path(self.dirs[name].name, "chat-out")
        out.mkdir(exist_ok=True)
        n[0] += 1
        (out / "new").write_bytes(text.encode("utf-8"))
        os.replace(out / "new", out / ("%016d%s.txt" % (n[0], ".match" if match else ".to-" + to if to else "")))

    def rows(self, name):
        try:
            text = Path(self.dirs[name].name, "chat.txt").read_text("utf-8")
        except OSError:
            return []
        return [r.split("\t")[1:] for r in text.split("\n") if r.startswith("msg")]

    def private(self, name):
        """(who, marks, reached, name, text) of the private ones."""
        try:
            text = Path(self.dirs[name].name, "chat.txt").read_text("utf-8")
        except OSError:
            return []
        return [tuple(r.split("\t")[3:]) for r in text.split("\n") if r.startswith("pm")]

    def others(self, name):
        """The players it can write to: name -> (key, other, code)."""
        try:
            text = Path(self.dirs[name].name, "chat.txt").read_text("utf-8")
        except OSError:
            return {}
        return {r.split("\t")[4]: tuple(r.split("\t")[1:4]) for r in text.split("\n") if r.startswith("who")}

    def texts(self, name):
        return [r[6] for r in self.rows(name)]

    def two(self, **kw):
        a, b = self.node("PlayerA", **kw), self.node("PlayerB")
        self.link(a, b)
        return a, b

    def test_a_message_is_read_by_everyone_else(self):
        a, b, c = self.node("PlayerA"), self.node("PlayerB"), self.node("PlayerC")
        self.link(a, b, c)
        self.say("PlayerA", "¿Jugamos? 一起玩吗\tnow")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") and self.texts("PlayerC")))
        for who in ("PlayerB", "PlayerC"):
            (_, _, key, other, _, name, text), = self.rows(who)
            self.assertEqual((other, name, text), ("", "PlayerA", "¿Jugamos? 一起玩吗 now"))
            self.assertEqual(key, a.node.chat.key.public.hex()[:32])
        self.assertTrue(self.wait(lambda: self.rows("PlayerA")[0][4] == "2"))       # both have it
        self.assertEqual(self.rows("PlayerA")[0][2], "me")
        self.assertEqual(a.node.chat.out, [])
        self.assertIn("on\t2\t\n", Path(self.dirs["PlayerA"].name, "chat.txt").read_text("utf-8"))
        self.say("PlayerB", "yes")
        self.assertTrue(self.wait(lambda: self.texts("PlayerA")[-1:] == ["yes"]))
        self.assertFalse([t for t in self.lines if "Jugamos" in t or "yes" in t])   # nothing of it in a log

    def test_through_a_community_node(self):
        m = self.node("community", chat=False, community=True)
        a = self.node("PlayerA", direct=False, nodes=[("127.0.0.1", m.ports[3])])
        b = self.node("PlayerB", direct=False, nodes=[("127.0.0.1", m.ports[3])])
        self.assertTrue(self.wait(lambda: a.call(lambda: len(a.node.chat.readers())) == 1 and
                                  b.call(lambda: len(b.node.chat.readers())) == 1, 30))
        self.assertIsNotNone(a.node.peers[b.node.id].via)
        self.say("PlayerA", "你" * 200)                 # the longest there is
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["你" * 200]))
        self.assertTrue(self.wait(lambda: self.rows("PlayerA")[0][4] == "1"))

    def test_the_longest_message_is_one_datagram(self):
        a, b = self.two()
        sent, real = [], a.node.t.sendto
        a.node.t.sendto = lambda data, addr: (sent.append(len(data)), real(data, addr))
        self.say("PlayerA", "你" * 200)
        self.assertTrue(self.wait(lambda: self.texts("PlayerB")))
        self.assertLess(max(sent), 1200)

    def test_lost_datagrams(self):
        """The first of a message and the first answer to it are lost: it comes in, once."""
        a, b = self.two()
        lost = {"chat": 1, "chatok": 1}

        def losing(real):
            def send(p, /, **m):
                if lost.get(m["t"]):
                    lost[m["t"]] -= 1
                else:
                    real(p, **m)
            return send
        a.node.send_to, b.node.send_to = losing(a.node.send_to), losing(b.node.send_to)
        self.say("PlayerA", "hello")
        self.assertTrue(self.wait(lambda: self.rows("PlayerA") and self.rows("PlayerA")[0][4] == "1", 12))
        self.assertEqual(lost, {"chat": 0, "chatok": 0})
        self.assertEqual(self.texts("PlayerB"), ["hello"])

    def test_nobody_there(self):
        a = self.node("PlayerA")
        self.say("PlayerA", "anyone?")
        self.assertTrue(self.wait(lambda: self.texts("PlayerA") == ["anyone?"]))
        self.assertEqual((self.rows("PlayerA")[0][4], a.node.chat.out), ("0", []))

    def test_nobody_else_can_write_it(self):
        a, b, c = self.node("PlayerA"), self.node("PlayerB"), self.node("PlayerC")
        self.link(a, b, c)
        k, was, real = c.node.b64, [], a.node.send_to
        a.node.send_to = lambda p, **m: (was.append(m) if m["t"] == "chat" else None, real(p, **m))
        self.say("PlayerA", "mine")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["mine"] and self.texts("PlayerC") == ["mine"]))
        good = {x: v for x, v in was[0].items() if x != "id"}
        for change in ({}, {"x": k(b"other")}, {"n": "PlayerZ"}, {"s": good["s"] + 1}, {"g": k(bytes(64))},
                       {"k": k(c.node.chat.key.public)}, {"x": 5}, {"g": None}, {"s": "1"}, {"n": "me\tx"}):
            c.call(lambda m=dict(good, **change): c.node.send_to(c.node.peers[b.node.id], **m))     # C's node says it
        time.sleep(0.5)
        self.assertEqual(self.texts("PlayerB"), ["mine"])
        self.say("PlayerC", "still there")                          # and B's node goes on
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["mine", "still there"]))

    def test_the_same_one_again_is_shown_once(self):
        a, b = self.two()
        was, real = [], a.node.send_to
        a.node.send_to = lambda p, **m: (was.append(m) if m["t"] == "chat" else None, real(p, **m))
        self.say("PlayerA", "once")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB")))
        for _ in range(20):
            a.call(lambda: real(a.node.peers[b.node.id], **{x: v for x, v in was[0].items() if x != "id"}))
        time.sleep(0.6)
        self.assertEqual(self.texts("PlayerB"), ["once"])

    def test_a_flood(self):
        """A node that sends as fast as it can: a few come in, and another player's still do."""
        a, b, c = self.node("PlayerA"), self.node("PlayerB"), self.node("PlayerC")
        self.link(a, b, c)

        def flood():
            chat, to = a.node.chat, a.node.peers[b.node.id]
            for i in range(60):
                text = "spam %d" % i
                a.node.send_to(to, t="chat", k=a.node.b64(chat.key.public), n="PlayerA", s=i,
                               x=a.node.b64(text.encode()), g=a.node.b64(chat.key.sign(mp_chat.signed(a.node.id, "PlayerA", i, text))))
        a.call(flood)
        self.say("PlayerC", "hello")
        self.assertTrue(self.wait(lambda: "hello" in self.texts("PlayerB")))
        self.assertLessEqual(sum(t.startswith("spam") for t in self.texts("PlayerB")), mp_chat.HEAR_BURST + 2)

    def test_our_own_wait_their_turn(self):
        self.two()
        for i in range(8):
            self.say("PlayerA", "line %d" % i)
        time.sleep(1.0)
        n = len(self.texts("PlayerA"))
        self.assertTrue(mp_chat.SAY_BURST <= n < 8, n)
        self.assertTrue(self.wait(lambda: len(self.texts("PlayerB")) == 8, 12))
        self.assertEqual(self.texts("PlayerB"), ["line %d" % i for i in range(8)])

    def test_a_blocked_player(self):
        a, b = self.two()
        self.say("PlayerA", "before")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["before"]))
        f = Path(self.dirs["PlayerB"].name, "chat-blocked.txt")
        f.write_text(self.rows("PlayerB")[0][2] + "\tPlayerA\n", "utf-8")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == []))
        self.say("PlayerA", "after")
        self.assertTrue(self.wait(lambda: [r[4] for r in self.rows("PlayerA")] == ["1", "1"]))      # A is not told
        self.assertEqual(self.texts("PlayerB"), [])
        f.unlink()
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["before"]))
        self.say("PlayerA", "again")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["before", "again"]))

    def test_a_name_with_another_key(self):
        a, b = self.two()
        self.say("PlayerA", "me")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["me"]))
        a.end()
        x = self.node("PlayerA")                # the same name, another folder
        x.call(x.node.contact, ("127.0.0.1", b.ports[3]))
        self.assertTrue(self.wait(lambda: x.call(lambda: len(x.node.chat.readers())) == 1))
        self.say("PlayerA", "me too")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["me", "me too"]))
        self.assertEqual([r[3] for r in self.rows("PlayerB")], ["", "other"])

    def test_started_again(self):
        """The key and what was said are there again; what was written with no node there is not sent."""
        a, b = self.two()
        key, d = a.node.chat.key.public, self.dirs["PlayerA"]
        self.say("PlayerA", "one")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["one"] and self.rows("PlayerA")[0][4] == "1"))
        time.sleep(0.4)
        a.end()
        self.say("PlayerA", "nobody took it")
        a = self.node("PlayerA", folder=d)
        self.assertEqual(a.node.chat.key.public, key)
        a.call(a.node.contact, ("127.0.0.1", b.ports[3]))
        self.assertTrue(self.wait(lambda: a.call(lambda: len(a.node.chat.readers())) == 1))
        self.say("PlayerA", "two")
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["one", "two"]))
        self.assertEqual([(r[0], r[6]) for r in self.rows("PlayerA")], [("1", "one"), ("2", "two")])
        self.assertEqual([r[3] for r in self.rows("PlayerB")], ["", ""])

    def head(self, name):
        try:
            return Path(self.dirs[name].name, "chat.txt").read_text("utf-8").split("\n")[0]
        except OSError:
            return ""

    def test_in_a_match_only_its_players(self):
        a, b, c = self.node("PlayerA"), self.node("PlayerB"), self.node("PlayerC")
        self.link(a, b, c)
        self.say("PlayerA", "nobody", match=True)       # in none: not for the others by mistake
        self.assertTrue(self.wait(lambda: self.texts("PlayerA") == ["nobody"]))

        def world(n, on):
            n.node.world = {"wid": 1, "players": [{"id": x.node.id, "name": x.node.name} for x in (a, b)]} if on else None
            n.node.playing = on
        for n in (a, b):
            n.call(world, n, True)
        self.assertTrue(self.wait(lambda: self.head("PlayerA") == self.head("PlayerB") == "on\t2\t1"))
        self.assertTrue(self.wait(lambda: self.head("PlayerC") == "on\t2\t"))
        self.say("PlayerA", "left side", match=True)
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["left side"]))
        self.assertEqual(self.rows("PlayerB")[0][3], "match")
        self.assertTrue(self.wait(lambda: self.rows("PlayerA")[-1][3:5] == ["match", "1"]))
        self.say("PlayerA", "for all")
        self.assertTrue(self.wait(lambda: self.texts("PlayerC") == ["for all"]))
        self.assertTrue(self.wait(lambda: self.texts("PlayerB") == ["left side", "for all"]))
        self.assertEqual(self.rows("PlayerB")[1][3], "")

        got, real = [], c.node.handle                    # one who says it to somebody who is not in the match
        c.node.handle = lambda m, *w, **k: (got.append(m.get("t")), real(m, *w, **k))
        m, to = a.call(lambda: (a.node.chat.say("not yours", time.monotonic(), True),
                                (a.node.chat.out[-1][0], list(a.node.chat.out[-1][2])))[1])
        self.assertEqual(to, [b.node.id])
        a.call(lambda: a.node.send_to(a.node.peers[c.node.id], **m))
        self.assertTrue(self.wait(lambda: "chat" in got))
        a.call(lambda: a.node.send_to(a.node.peers[c.node.id], **{k: v for k, v in m.items() if k != "w"}))
        time.sleep(0.5)
        self.assertEqual(self.texts("PlayerC"), ["for all"])    # nor with its mark taken off: that is signed too

        b.call(world, b, False)                          # b has left
        self.say("PlayerA", "still here?", match=True)
        time.sleep(1.0)
        self.assertNotIn("still here?", self.texts("PlayerB"))
        self.assertEqual(self.rows("PlayerA")[-1][4], "0")

    def test_private_is_for_one(self):
        m = self.node("community", chat=False, community=True)
        kw = dict(direct=False, nodes=[("127.0.0.1", m.ports[3])])
        a, b, c = self.node("PlayerA", **kw), self.node("PlayerB", **kw), self.node("PlayerC", **kw)
        self.assertTrue(self.wait(lambda: all(len(self.others(n)) == 2 for n in ("PlayerA", "PlayerB", "PlayerC")), 30))
        self.assertIsNotNone(a.node.peers[b.node.id].via)
        key, other, code = self.others("PlayerA")["PlayerB"]
        self.assertEqual((key, other), (b.node.chat.key.public.hex()[:32], ""))
        self.assertRegex(code, r"^\d{5} \d{5} \d{5}$")
        self.assertEqual(code, self.others("PlayerB")["PlayerA"][2])        # the two read the same
        self.assertNotEqual(code, self.others("PlayerC")["PlayerA"][2])

        between, real = [], m.node.received                  # what the node between gets to see
        m.node.received = lambda d, addr: (between.append(d), real(d, addr))[1]
        words = "Treffen um acht " + "你" * 184       # as long as one can be
        self.say("PlayerA", words, to=key)
        self.assertTrue(self.wait(lambda: self.private("PlayerB")))
        self.assertEqual(self.private("PlayerB"), [(a.node.chat.key.public.hex()[:32], "", "0", "PlayerA", words)])
        self.assertTrue(self.wait(lambda: self.private("PlayerA") == [(key, "out", "1", "PlayerB", words)]))
        self.say("PlayerB", "ok", to=a.node.chat.key.public.hex()[:32])
        self.assertTrue(self.wait(lambda: self.private("PlayerA")[-1][1:] == ("", "0", "PlayerB", "ok")))
        self.assertEqual((self.private("PlayerC"), self.rows("PlayerC"), self.rows("PlayerB")), ([], [], []))
        self.assertFalse([t for t in self.lines if "Treffen" in t])
        self.assertTrue([d for d in between if b"chatpm" in d])
        self.assertLess(max(map(len, between)), 1200)
        self.assertFalse([d for d in between if b"Treffen" in d or mp_p2p.b64(words.encode())[:20].encode() in d])

    def test_private_cannot_be_passed_off(self):
        a, b, c = self.node("PlayerA"), self.node("PlayerB"), self.node("PlayerC")
        self.link(a, b, c)
        self.assertTrue(self.wait(lambda: all(len(self.others(n)) == 2 for n in ("PlayerA", "PlayerB", "PlayerC"))))
        got, real = [], b.node.handle
        b.node.handle = lambda m, *w, **k: (got.append(m), real(m, *w, **k))[1]
        self.say("PlayerA", "mine", to=self.others("PlayerA")["PlayerB"][0])
        self.assertTrue(self.wait(lambda: self.private("PlayerB")))
        pm = next({k: v for k, v in m.items() if k != "id"} for m in got if m["t"] == "chatpm")
        c.call(lambda: c.node.send_to(c.node.peers[b.node.id], **pm))                       # another node says it
        a.call(lambda: a.node.send_to(a.node.peers[b.node.id], **dict(pm, s=pm["s"] + 1)))  # under another number
        a.call(lambda: a.node.send_to(a.node.peers[b.node.id], **pm))                       # and once more
        a.call(lambda: a.node.send_to(a.node.peers[c.node.id], **pm))                       # to somebody else
        self.assertTrue(self.wait(lambda: sum("does not open" in t for t in self.lines) == 3))
        self.assertEqual((len(self.private("PlayerB")), self.private("PlayerC")), (1, []))

        keys = a.call(lambda: (a.node.chat.box_said, a.node.chat.who.copy()))[0]            # another node says our keys
        b.call(lambda: (b.node.chat.who.pop(c.node.id), b.node.chat.met(b.node.peers[c.node.id], dict(keys))))
        self.assertTrue([t for t in self.lines if "a key whose signature is not good" in t])
        self.assertNotIn(c.node.id, b.node.chat.who)

    def test_private_to_one_who_is_gone_or_takes_none(self):
        a, b, c = self.node("PlayerA"), self.node("PlayerB"), self.node("PlayerC", chat_private=False)
        self.link(a, b, c)
        self.assertTrue(self.wait(lambda: list(self.others("PlayerA")) == ["PlayerB"]))
        time.sleep(0.5)
        self.assertEqual((list(self.others("PlayerA")), self.others("PlayerC")), (["PlayerB"], {}))
        key, kc = self.others("PlayerA")["PlayerB"][0], c.node.chat.key.public.hex()[:32]
        self.say("PlayerA", "hello", to=key)
        self.assertTrue(self.wait(lambda: self.private("PlayerB")))
        b.end()
        a.call(lambda: a.node.peers.pop(b.node.id, None))
        self.assertTrue(self.wait(lambda: not self.others("PlayerA")))
        for k in (key, kc):
            self.say("PlayerA", "for nobody else", to=k)
        self.assertTrue(self.wait(lambda: len(self.private("PlayerA")) == 3))
        self.assertEqual([r[2:4] for r in self.private("PlayerA")], [("1", "PlayerB"), ("0", "PlayerB"), ("0", "?")])
        time.sleep(0.5)
        self.assertEqual((self.texts("PlayerC"), self.private("PlayerC")), ([], []))    # never to the others instead

    def test_private_and_blocked(self):
        a, b = self.two()
        self.assertTrue(self.wait(lambda: self.others("PlayerA") and self.others("PlayerB")))
        ka, kb = a.node.chat.key.public.hex()[:32], b.node.chat.key.public.hex()[:32]
        Path(self.dirs["PlayerB"].name, "chat-blocked.txt").write_text(ka + "\tPlayerA\n", encoding="utf-8")
        self.assertTrue(self.wait(lambda: not self.others("PlayerB")))
        self.say("PlayerA", "hey", to=kb)
        self.assertTrue(self.wait(lambda: self.private("PlayerA") and self.private("PlayerA")[0][2] == "1"))   # not told
        self.assertEqual(self.private("PlayerB"), [])

    def test_a_flood_leaves_the_private_ones(self):
        rows = [{"kind": "pm", "n": 0}] + [{"kind": "msg", "n": i} for i in range(1, 300)]
        left = mp_chat.Chat.newest(rows)
        self.assertEqual((left[0]["n"], len(left), left[-1]["n"]), (0, 101, 299))

    def test_one_without_chat_is_not_sent_any(self):
        a, b = self.node("PlayerA"), self.node("PlayerB", chat=False)
        self.link(a, b)
        got, real = [], b.node.handle
        b.node.handle = lambda m, *w, **k: (got.append(m.get("t")), real(m, *w, **k))
        self.say("PlayerA", "hello?")
        self.assertTrue(self.wait(lambda: self.texts("PlayerA") == ["hello?"]))
        time.sleep(0.3)
        self.assertNotIn("chat", got)
        self.assertEqual(self.rows("PlayerA")[0][4], "0")
        self.assertFalse(Path(self.dirs["PlayerB"].name, "chat.txt").exists())


if __name__ == "__main__":
    unittest.main()
