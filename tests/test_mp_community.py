#!/usr/bin/env python3
"""The community node (scripts/mp_p2p.py community; docs/COMMUNITY_NODE.md): whether its port is proven to be reached,
what it lets one address have, and the one file it comes in (scripts/community_node.py), run as its owner runs it: two
players' nodes behind routers that map by destination meet over it, get the same world and a game's datagram through.

Everything is on this PC: made-up STUN servers on 127.0.0.1 with 127.0.0.2 as their other address, no DHT.

Usage:
    python tests/test_mp_community.py
"""
import asyncio
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "ps3recomp" / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import community_node  # noqa: E402
import mp_p2p  # noqa: E402
import mp_reach  # noqa: E402
import np_signaling_server as nss  # noqa: E402
import test_mp_nat as nat_t  # noqa: E402


class Stun(asyncio.DatagramProtocol):
    """A STUN server: other is the address it names, back the socket its changed answer comes from (None: it sends
    none, or a firewall in front of the one who asked takes it)."""

    def __init__(self, other=("127.0.0.2", 3479), back=None):
        self.other, self.back, self.asked = other, back, []

    def connection_made(self, t):
        self.t = t

    def datagram_received(self, data, addr):
        change = len(data) > 20
        self.asked.append(change)
        port, ip = addr[1] ^ (mp_reach.COOKIE >> 16), struct.unpack(">I", socket.inet_aton(addr[0]))[0] ^ mp_reach.COOKIE
        body = struct.pack(">HHHHI", mp_reach.XOR_MAPPED, 8, 1, port, ip)
        if self.other:
            body = struct.pack(">HH3sx", 0x8022, 3, b"abc") + body      # an attribute of no use here, padded
            body += struct.pack(">HHHH", mp_reach.OTHER_ADDRESS, 8, 1, self.other[1]) + socket.inet_aton(self.other[0])
        answer = struct.pack(">HHI", mp_reach.ANSWER, len(body), mp_reach.COOKIE) + data[8:20] + body
        if not change:
            self.t.sendto(answer, addr)
        elif self.back is not None:
            self.back.sendto(answer, addr)


class Reached(unittest.TestCase):
    def check(self, *servers):
        """servers: (other address named, where the changed answer comes from: "other", "same" or None)."""
        async def run():
            loop, made, old = asyncio.get_running_loop(), [], mp_reach.WAIT
            mp_reach.WAIT = 0.1
            other, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, local_addr=("127.0.0.2", 0))
            for named, back in servers:
                t, s = await loop.create_datagram_endpoint(lambda: Stun(named), local_addr=("127.0.0.1", 0))
                s.back = {"other": other, "same": t, None: None}[back]
                made.append(s)

            class Port(asyncio.DatagramProtocol):
                def datagram_received(self, data, addr):
                    self.last = data
                    if mp_reach.is_answer(data):
                        reach.received(data, addr)
            t, _ = await loop.create_datagram_endpoint(Port, local_addr=("127.0.0.1", 0))
            reach = mp_reach.Reach(t.sendto, [s.t.get_extra_info("sockname") for s in made], private=True)
            try:
                proven, seen, able = await reach.check()
                self.assertEqual(reach.pending, {})
                return proven, seen == [t.get_extra_info("sockname")], able
            finally:
                mp_reach.WAIT = old
                for x in [t, other] + [s.t for s in made]:
                    x.close()
        return asyncio.run(run())

    def test_an_answer_from_the_other_address_proves_it(self):
        self.assertEqual(self.check((("127.0.0.2", 3479), "other")), (True, True, 1))

    def test_one_of_several_is_enough(self):
        self.assertEqual(self.check((("127.0.0.2", 1), None), (None, None), (("127.0.0.2", 1), "other")), (True, True, 2))

    def test_none_coming_does_not(self):
        self.assertEqual(self.check((("127.0.0.2", 3479), None)), (False, True, 1))

    def test_an_answer_from_the_same_address_does_not(self):
        self.assertEqual(self.check((("127.0.0.2", 3479), "same")), (False, True, 1))

    def test_a_server_with_one_address_is_not_asked(self):
        self.assertEqual(self.check((None, "other"), (("127.0.0.1", 9), "other")), (False, True, 0))

    def test_no_server(self):
        self.assertEqual(self.check(), (False, False, 0))

    def test_a_player_coming_in_by_itself_proves_it(self):
        def node():
            return mp_p2p.Node("community", self.lines.append, node_port=0, lan=False, dht=False, community=True)
        hello = {"t": "hello", "v": mp_p2p.PROTOCOL, "id": "1" * 16, "name": "A"}
        for change, addr, asked, proven in (({}, "8.8.8.8", None, "player"),
                                            ({}, "192.168.1.5", None, None),            # the same network
                                            ({"re": 1}, "8.8.8.8", None, None),         # an answer to ours
                                            ({}, "8.8.8.8", ("8.8.8.8", 9), None)):     # its router lets us in by now
            self.lines = []
            n = node()
            n.t = type("T", (), {"sendto": lambda self, data, addr: None})()
            if asked:
                n.send_json(asked, t="hello")
            n.handle(dict(hello, **change), (addr, 5000))
            self.assertEqual(n.reached, proven, (change, addr, asked))


class Limits(unittest.TestCase):
    def setUp(self):
        self.lines, self.sent = [], []
        self.n = mp_p2p.Node("community", self.lines.append, node_port=0, lan=False, dht=False, community=True)
        self.n.t = self
        self.now, self.clock = 1000.0, mp_p2p.time.monotonic
        mp_p2p.time.monotonic = lambda: self.now
        self.addCleanup(setattr, mp_p2p.time, "monotonic", self.clock)

    def sendto(self, data, addr):
        self.sent.append((data, addr))

    def hello(self, i, ip):
        self.n.handle({"t": "hello", "v": mp_p2p.PROTOCOL, "id": "%016x" % i, "name": "P%d" % i}, (ip, 2000 + i))

    def test_the_nodes_of_one_address(self):
        for i in range(1, mp_p2p.NODES_PER_IP + 6):
            self.hello(i, "8.8.8.8")
        self.assertEqual(len(self.n.peers), mp_p2p.NODES_PER_IP)
        self.hello(100, "8.8.4.4")
        self.assertEqual(len(self.n.peers), mp_p2p.NODES_PER_IP + 1)
        self.assertEqual(sum("no room" in line for line in self.lines), 1)

    def test_all_the_nodes(self):
        for i in range(mp_p2p.NODES_MAX + 5):
            self.hello(i, "8.8.%d.%d" % (i // 200, i % 200))
        self.assertEqual(len(self.n.peers), mp_p2p.NODES_MAX)

    def test_what_is_said_to_one_address(self):
        """Someone who writes another's address on their packets has little sent there; the others go on."""
        for _ in range(2000):
            self.n.send_json(("8.8.8.8", 1), t="ping", x="y" * 100)
        said = sum(len(d) for d, a in self.sent if a[0] == "8.8.8.8")
        self.assertLessEqual(said, mp_p2p.SAY_BURST)
        self.assertGreater(said, mp_p2p.SAY_BURST - 200)
        self.sent.clear()
        self.n.send_json(("8.8.4.4", 1), t="ping")
        self.assertEqual(len(self.sent), 1)
        left = mp_p2p.SAY_BURST - said
        self.now += 1.0
        for _ in range(2000):
            self.n.send_json(("8.8.8.8", 1), t="ping", x="y" * 100)
        self.assertLessEqual(sum(len(d) for d, a in self.sent[1:]), mp_p2p.SAY_RATE + left)

    def test_a_players_node_has_no_such_limits(self):
        n = mp_p2p.Node("A", self.lines.append, node_port=0, lan=False, dht=False)
        self.assertEqual((n.say_limit, n.game_limit, n.pairs), (None, None, mp_p2p.RELAY_PAIRS))

    def test_a_pairs_game(self):
        self.hello(1, "8.8.8.8")
        self.hello(2, "8.8.4.4")
        self.sent.clear()
        data = bytes.fromhex("%016x" % 2) + mp_p2p.MAGIC + bytes([mp_p2p.V_RELAY]) + b"x" * 987
        for _ in range(3000):
            self.n.carry_datagram(data, ("8.8.8.8", 2001))
        self.assertEqual(len(self.sent), mp_p2p.GAME_BURST // len(data))
        self.assertEqual(self.sent[0][1], ("8.8.4.4", 2002))
        self.assertEqual(self.n.totals["over"], 3000 - len(self.sent))
        self.n.say_totals(self.now)
        self.assertIn("left out", self.lines[-1])

    def test_a_name_cannot_write_on_the_screen(self):
        self.assertEqual(mp_p2p.printable("node 1 (\x1b[2J\nA\u202e, \u00c9\u4e00)"), "node 1 (?[2J?A?, \u00c9\u4e00)")

    def test_addresses_stay_out_of_the_log(self):
        a = mp_p2p.hide_addresses("node 1 (A, hard) at 203.0.113.7:5000, 203.0.113.8:1; node port 36102 on 0.0.0.0")
        self.assertNotIn("203.0", a)
        self.assertIn("node port 36102 on 0.0.0.0", a)
        one, two = mp_p2p.hide_addresses("203.0.113.7"), mp_p2p.hide_addresses("203.0.113.8")
        self.assertNotEqual(one, two)
        self.assertEqual(one, mp_p2p.hide_addresses("203.0.113.7"))


class ListOfNodes(unittest.TestCase):
    """What a player's node writes of the community nodes, for the launcher's list."""

    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="node-")
        self.addCleanup(d.cleanup)
        self.n = mp_p2p.Node("A", node_port=0, lan=False, dht=False, status_file=os.path.join(d.name, "players.txt"))
        self.n.send_to = lambda p, /, **m: None

    def hello(self, ch, name, **m):
        self.n.hello_in(dict({"id": ch * 16, "v": mp_p2p.PROTOCOL, "name": name, "re": 1, "relays": True}, **m),
                        ("127.0.0.1", 1000 + ord(ch)))
        return self.n.peers[ch * 16]

    def lines(self):
        self.n.write_status()
        return Path(self.n.status_file).read_text(encoding="utf-8").splitlines()

    def test_the_list(self):
        far = self.hello("1", "community", title="Example (Oslo)", players=3)
        near = self.hello("2", "community", title="Near", players=5)
        old = self.hello("3", "community")                     # one up to 0.7.3: no name, no count
        b = self.hello("4", "PlayerB")
        far.rtt, near.rtt = 265.4, 32.0
        old.knows = {"4" * 16: {"name": "PlayerB"}, "1" * 16: {"name": "community"}}
        self.assertEqual(self.lines(), ["me\t?\tready\t1", "node\t32\t5\t-\tNear\t127.0.0.1:1050",
                                        "node\t265\t3\t-\tExample (Oslo)\t127.0.0.1:1049",
                                        "node\t?\t2\t-\t\t127.0.0.1:1051", "player\tready\tdirect\tPlayerB"])
        b.via, b.addr = far, None                              # through it: in use, and named at the player
        self.assertEqual(self.lines()[1], "node\t265\t3\tused\tExample (Oslo)\t127.0.0.1:1049")
        self.assertEqual(self.lines()[-1], "player\tready\tthrough\tPlayerB\t\tExample (Oslo)")
        self.n.build, b.build = "0" * 16, "1" * 16             # with other multiplayer data as well
        self.assertEqual(self.lines()[-1], "player\tready\tthrough\tPlayerB\tother\tExample (Oslo)")
        self.n.on_ping(far, {"title": "Example (Oslo)", "players": 4})
        self.assertEqual(self.lines()[1], "node\t265\t4\tused\tExample (Oslo)\t127.0.0.1:1049")

    def test_what_a_node_says_is_not_trusted(self):
        for title, shown in (("a\tb\nplayer\tready", "abplayerready"), ("\u202eabc\x1b[2J", "abc[2J"), ("x" * 99, "x" * 24),
                             (7, ""), (None, ""), ("  two   words ", "two words")):
            self.assertEqual(self.hello("1", "community", title=title, players=1).title, shown)
        for players in (-1, 10000, "3", True, 1.5, None, [1]):
            self.assertIsNone(self.hello("1", "community", players=players).guests)
        p = self.hello("5", "Player", title="Official", players=9)      # a player is no node, whatever it says
        self.assertEqual((p.title, p.guests, len(self.n.community_nodes())), ("", None, 1))

    def test_whom_a_node_counts(self):
        n = self.n = mp_p2p.Node("community", node_port=0, lan=False, dht=False, community=True, title="Example")
        n.send_to = lambda p, /, **m: None
        self.assertEqual((n.hello(0)["title"], n.hello(0)["players"]), ("Example", 0))
        self.hello("1", "PlayerA")
        self.hello("2", "community")                           # another node, and one only reached through it
        c = self.hello("3", "PlayerC")
        c.via, c.addr = n.peers["2" * 16], None
        self.assertEqual(n.about(), {"title": "Example", "players": 1})
        self.assertNotIn("players", mp_p2p.Node("A", node_port=0, lan=False, dht=False).hello(0))


class Choice(unittest.TestCase):
    """The community node a player chose in the launcher, and those of last time."""

    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="node-")
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.sent, self.log = [], []
        self.n = self.node()
        self.far, self.near = self.hello("1", "community", title="Far", players=1), self.hello(
            "2", "community", title="Near", players=1)
        self.b = self.hello("3", "PlayerB", ways=True)
        self.far.rtt, self.near.rtt = 200.0, 20.0
        self.far.knows = {self.b.id: {"rtt": 100}}
        self.near.knows = {self.b.id: {"rtt": 10}}
        self.b.via, self.b.addr = self.near, None

    def node(self, **kw):
        n = mp_p2p.Node("A", self.log.append, node_port=0, lan=False, private=True, status_file=str(self.dir / "players.txt"),
                        pick_file=str(self.dir / "node-choice.txt"), nodes_file=str(self.dir / "nodes.json"), **kw)
        n.send_to = lambda p, /, **m: self.sent.append((p.id, m))
        n.send_json = lambda a, /, **m: self.sent.append((a, m))
        return n

    def hello(self, ch, name, **m):
        self.n.hello_in(dict({"id": ch * 16, "v": mp_p2p.PROTOCOL, "name": name, "re": 1, "relays": True}, **m),
                        ("127.0.0.1", 1000 + ord(ch)))
        return self.n.peers[ch * 16]

    def choose(self, text):
        (self.dir / "node-choice.txt").write_text(text, encoding="ascii")
        self.look()

    def look(self):
        self.n.pick_looked = self.n.ways_looked = -1e9
        self.n.read_pick(time.monotonic())
        self.n.say_pick()
        self.n.better_ways(time.monotonic())

    def test_the_chosen_one_is_used_though_it_is_slower(self):
        self.look()
        self.assertIs(self.b.via, self.near)
        self.choose("127.0.0.1:1049")
        self.assertIs(self.b.via, self.far)
        self.assertEqual([m["pick"] for to, m in self.sent if to == self.b.id and m["t"] == "ping"][-1:], [self.far.id])
        self.assertEqual(self.n.hello(0)["pick"], self.far.id)
        self.look()                                     # and it stays, the quicker one beside it
        self.assertIs(self.b.via, self.far)
        self.n.write_status()
        rows = [x for x in (self.dir / "players.txt").read_text(encoding="utf-8").splitlines() if x.startswith("node")]
        self.assertEqual(rows, ["node\t200\t1\tused\tFar\t127.0.0.1:1049\tpick", "node\t20\t1\t-\tNear\t127.0.0.1:1050"])
        (self.dir / "node-choice.txt").unlink()         # automatic again
        self.look()
        self.assertIs(self.b.via, self.near)
        self.assertIsNone(self.n.hello(0)["pick"])

    def test_the_quickest_while_the_chosen_one_is_no_use(self):
        self.far.knows = {}                             # it does not reach the other player
        self.choose("127.0.0.1:1049")
        self.assertIs(self.b.via, self.near)
        self.far.knows = {self.b.id: {"rtt": 900}}      # too far: the game puts a player out
        self.look()
        self.assertIs(self.b.via, self.near)
        self.far.knows = {self.b.id: {"rtt": 100}}
        self.look()
        self.assertIs(self.b.via, self.far)
        self.n.drop(self.far, "lost")                   # gone in the middle
        self.assertIs(self.b.via, self.near)
        self.look()
        self.assertIsNone(self.n.pick_said)
        self.n.write_status()
        self.assertIn("node\t?\t0\taway\t\t127.0.0.1:1049\tpick", (self.dir / "players.txt").read_text(encoding="utf-8"))

    def test_the_other_players_choice_counts_too(self):
        self.n.on_ping(self.b, {"pick": self.far.id})
        self.look()
        self.assertIs(self.b.via, self.far)
        self.n.on_ping(self.b, {"pick": None})
        self.look()
        self.assertIs(self.b.via, self.near)
        self.n.on_ping(self.b, {"pick": self.b.id})     # a player is no community node
        self.look()
        self.assertIs(self.b.via, self.near)
        for x in (7, "x", "1" * 17, ["1" * 16], {}):
            self.n.on_ping(self.b, {"pick": x})
            self.assertIsNone(self.b.pick)

    def test_two_choices_come_to_one(self):
        """Each of the two chose another: both sides take the same."""
        for ours, theirs in (("0" * 16, "f" * 16), ("f" * 16, "0" * 16)):
            self.n.id = ours
            b = self.hello(theirs[0], "PlayerC", ways=True)
            self.far.knows[b.id] = self.near.knows[b.id] = {"rtt": 10}
            b.via, b.addr = self.near, None
            self.choose("127.0.0.1:1049")
            self.n.on_ping(b, {"pick": self.near.id})
            self.look()
            self.assertIs(b.via, self.far if ours < theirs else self.near)
            del self.n.peers[b.id]

    def test_a_player_reached_straight_stays_so(self):
        self.b.via, self.b.addr = None, ("127.0.0.1", 1051)
        self.choose("127.0.0.1:1049")
        self.assertIsNone(self.b.via)

    def test_a_node_on_this_network_can_be_chosen(self):
        self.n.private = False                          # as a player's node is
        self.choose("127.0.0.1:1049")
        self.assertIs(self.b.via, self.far)

    def test_a_choice_that_is_none(self):
        for text in ("", "example.org:1", "127.0.0.1", "127.0.0.1:0", "127.0.0.1:99999", "127.0.0.1:x", "x" * 500):
            self.choose(text)
            self.assertIsNone(self.n.pick)
            self.assertIs(self.b.via, self.near)

    def test_the_nodes_of_last_time(self):
        self.n.use_dht = True
        self.n.keep_nodes()
        again = self.node()
        self.assertEqual({a: v[0] for a, v in again.kept.items()}, {("127.0.0.1", 1049): "Far", ("127.0.0.1", 1050): "Near"})

        async def run():
            self.sent.clear()
            t = asyncio.ensure_future(again.kept_loop())
            await asyncio.sleep(0.05)
            t.cancel()
        asyncio.run(run())
        self.assertEqual(sorted(to for to, m in self.sent if m["t"] == "hello"), [("127.0.0.1", 1049), ("127.0.0.1", 1050)])

        f = self.dir / "nodes.json"
        row = {"ip": "127.0.0.1", "port": 1, "name": "x", "seen": time.time()}
        f.write_text(json.dumps([dict(row, port=i + 1) for i in range(99)]), encoding="utf-8")
        self.assertEqual(len(self.node().kept), mp_p2p.KEPT_MAX)
        f.write_text(json.dumps([dict(row, seen=time.time() - mp_p2p.KEPT_FOR - 9)]), encoding="utf-8")
        self.assertEqual(self.node().kept, {})
        for bad in ("", "{", "[1]", "{}", "null", "7", json.dumps([dict(row, ip="example.org")]), json.dumps([dict(row, port=0)]),
                    json.dumps([{"ip": 1}])):
            f.write_text(bad, encoding="utf-8")
            self.assertEqual(self.node().kept, {}, bad)

    def test_the_first_look_up(self):
        n = self.n
        n.dht, n.started = object(), time.monotonic()
        now = n.started
        self.assertTrue(n.looking(now + 20))
        self.assertFalse(n.looking(now + 91))
        n.looked_at = now + 10
        self.assertTrue(n.looking(now + 11))
        self.assertFalse(n.looking(now + 15))
        n.use_dht = False
        self.assertFalse(n.looking(now + 1))

    def test_with_real_sockets(self):
        """Two players behind routers that map by destination, two community nodes: A chooses the one it does not use,
        both go through it, and through the other once it ends."""
        async def run():
            lines, nodes, real, until = [], [], [], nat_t.Routers.until
            for title in ("One", "Two"):
                c = mp_p2p.Node("community", lines.append, node_port=0, lan=False, dht=False, community=True, title=title)
                await c.start()
                nodes.append(c)
            at = [("127.0.0.1", c.port) for c in nodes]
            for name in ("PlayerA", "PlayerB"):
                n = mp_p2p.Node(name, lines.append, node_port=0, lan=False, dht=False, private=True, nodes=at,
                                pick_file=str(self.dir / name))
                await n.start(sam_port=0, geo_port=0, sig_port=0)
                real.append(n.t)
                n.t = nat_t.Nat(n, True)
                nodes.append(n)
            one, two, a, b = nodes
            both = lambda c: (b.id in a.peers and a.id in b.peers and a.peers[b.id].via is a.peers.get(c.id) and
                              b.peers[a.id].via is b.peers.get(c.id) and c.id in a.peers and c.id in b.peers)
            try:
                # At first each may go through a node of its own: equally near, neither is worth a change.
                between = lambda x, y: next((c for c in (one, two) if y.id in x.peers and c.id in x.peers and
                                             x.peers[y.id].via is x.peers[c.id]), None)
                ok = await until(self, lambda: between(a, b) and between(b, a) and
                                 all(x.id in c.peers for c in (one, two) for x in (a, b)), 25)
                self.assertTrue(ok, "\n".join(lines))
                other = two if between(a, b) is one else one
                (self.dir / "PlayerA").write_text("127.0.0.1:%d" % other.port, encoding="ascii")
                self.assertTrue(await until(self, lambda: both(other), 15), "\n".join(lines))
                other.to_all(t="bye")
                left = one if other is two else two
                self.assertTrue(await until(self, lambda: both(left), 15), "\n".join(lines))
            finally:
                for n in nodes:
                    n.close()
                for t in real:
                    t.close()

        old = mp_p2p.GOSSIP_EVERY
        mp_p2p.GOSSIP_EVERY = 0.5
        try:
            asyncio.run(run())
        finally:
            mp_p2p.GOSSIP_EVERY = old


class AtHome(unittest.TestCase):
    """The community node beside a player's own (online.community): up only while the internet reaches it."""

    def setUp(self):
        self.lines = []
        for mod, name, v in ((mp_reach, "WAIT", 0.05), (mp_p2p, "HOME_PROVEN", 0.3), (mp_p2p, "HOME_DOUBT", 0.2),
                             (mp_p2p, "HOME_AGAIN", 0.3), (mp_p2p, "CONTACT_AGAIN", 0.5), (mp_p2p, "GOSSIP_EVERY", 0.5)):
            self.addCleanup(setattr, mod, name, getattr(mod, name))
            setattr(mod, name, v)
        d = tempfile.TemporaryDirectory(prefix="node-")
        self.addCleanup(d.cleanup)
        self.dir = d.name

    def run_with(self, what, gateway=None):
        """what(own, player, stun, until): a player's node and the community node beside it, and a STUN server that
        does (stun.back) or does not get through to it."""
        async def run():
            loop = asyncio.get_running_loop()
            other, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, local_addr=("127.0.0.2", 0))
            t, stun = await loop.create_datagram_endpoint(Stun, local_addr=("127.0.0.1", 0))
            stun.elsewhere = other
            player = mp_p2p.Node("Anna", self.lines.append, node_port=0, lan=False, dht=False,
                                 status_file=os.path.join(self.dir, "players.txt"))
            await player.start(sam_port=0, geo_port=0, sig_port=0)
            own = mp_p2p.Node("community", self.lines.append, node_port=0, lan=False, dht=False, community=True, home=True,
                              title="Anna (Oslo)", stun={"servers": [t.get_extra_info("sockname")], "private": True})
            own.gateway_ip = gateway
            await own.start()
            player.kin, own.kin = own, player

            async def until(cond, seconds=8):
                for _ in range(int(seconds / 0.05)):
                    if cond():
                        return
                    await asyncio.sleep(0.05)
                self.fail("\n".join(self.lines))
            try:
                await what(own, player, stun, until)
            finally:
                own.close()
                player.close()
                t.close()
                other.close()
        asyncio.run(run())

    def mine(self):
        for _ in range(50):
            try:
                text = Path(self.dir, "players.txt").read_text(encoding="utf-8")
                return [x.split("\t") for x in text.splitlines() if x.startswith(("mine", "node"))]
            except OSError:         # being replaced
                time.sleep(0.01)

    def test_up_once_it_is_reached_and_down_when_it_is_no_more(self):
        async def what(own, player, stun, until):
            await until(lambda: own.home_state == "closed")
            self.assertFalse(own.up)
            await asyncio.sleep(0.6)
            self.assertEqual((own.peers, player.peers), ({}, {}))                   # nobody is sent to it, nor is ours
            self.assertEqual(self.mine(), [["mine", "closed", "0", "0", str(own.port)]])
            stun.back = stun.elsewhere                                              # the port was opened
            await until(lambda: own.up and own.id in player.peers and own.guests() == 1)
            await until(lambda: self.mine()[0] == ["mine", "open", "1", "0", str(own.port)] and len(self.mine()) == 2)
            self.assertEqual(self.mine()[1][4], "Anna (Oslo)")
            stun.back = None                                                        # and closed again
            await until(lambda: not own.up and own.id not in player.peers)
            self.assertEqual((own.home_state, own.peers), ("closed", {}))
        self.run_with(what)

    def test_another_nat_in_front(self):
        for gateway in ("192.168.1.2", "100.64.3.4", "203.0.113.9"):    # the servers see it at another address
            async def what(own, player, stun, until):
                await until(lambda: own.home_state != "checking")
                self.assertEqual((own.home_state, own.up), ("shared", False))
            self.run_with(what, gateway)

    def test_no_server_says_nothing_of_the_port(self):
        async def what(own, player, stun, until):
            stun.back = stun.elsewhere
            await until(lambda: own.up)
            stun.t.close()
            await asyncio.sleep(1.5)
            self.assertTrue(own.up)
        self.run_with(what)

    def test_a_player_who_comes_in_opens_it(self):
        n = mp_p2p.Node("community", self.lines.append, node_port=0, lan=False, dht=False, community=True, home=True)
        n.t = type("T", (), {"sendto": lambda self, data, addr: None})()
        hello = {"t": "hello", "v": mp_p2p.PROTOCOL, "id": "1" * 16, "name": "A"}
        n.handle(hello, ("192.168.1.5", 5000))
        self.assertEqual((n.up, n.peers), (False, {}))
        n.handle(hello, ("8.8.8.8", 5000))
        self.assertEqual((n.up, len(n.peers)), (True, 1))

    def test_what_others_are_told_of_this_pcs_player(self):
        n = mp_p2p.Node("community", node_port=0, lan=False, dht=False, community=True)
        said = []
        n.send_to = lambda p, /, **m: said.append((p.name, m))
        ours, far, near = (mp_p2p.Peer(c * 16, (ip, 5000)) for c, ip in zip("123", ("127.0.0.1", "8.8.8.8", "192.168.1.7")))
        for p, name in ((ours, "Ours"), (far, "Far"), (near, "Near")):
            p.name = name
            n.peers[p.id] = p

        def told(to):
            said.clear()
            n.gossip(to)
            return next(tuple(e["addr"]) for e in said[0][1]["list"] if e["name"] == "Ours")
        self.assertEqual(told(far), ("127.0.0.1", 5000))        # it did not say: nothing better is known
        ours.outside = ("203.0.113.5", 6000)
        self.assertEqual((told(far), told(near)), (("203.0.113.5", 6000), ("127.0.0.1", 5000)))
        ours.forwarded = ("203.0.113.5", 36102)
        self.assertEqual(told(far), ("203.0.113.5", 36102))
        said.clear()
        n.on_intro(far, {"to": ours.id})
        punch = {name: m["addrs"] for name, m in said}
        self.assertEqual(punch["Far"][0], ["203.0.113.5", 36102])
        self.assertNotIn(["127.0.0.1", 5000], punch["Far"])
        self.assertEqual(punch["Ours"], [["8.8.8.8", 5000]])

    def test_the_two_do_not_go_around_by_the_router(self):
        a = mp_p2p.Node("Anna", node_port=0, lan=False, dht=False)
        b = mp_p2p.Node("community", node_port=0, lan=False, dht=False, community=True, home=True)
        a.kin, b.kin, sent = b, a, []
        a.send_json = lambda addr, /, **m: sent.append(addr)
        b.outside = ("203.0.113.5", 36104)
        a.contact(("203.0.113.5", 36104))
        a.contact(("203.0.113.6", 36104))
        self.assertEqual(sent, [("203.0.113.6", 36104)])


class OneFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(prefix="node-")
        cls.addClassCleanup(cls.dir.cleanup)
        cls.pyz = community_node.write(os.path.join(cls.dir.name, community_node.NAME))

    def test_the_same_every_time_and_nothing_else_needed(self):
        again = community_node.write(os.path.join(self.dir.name, "again.pyz"))
        self.assertEqual(Path(self.pyz).read_bytes(), Path(again).read_bytes())
        # -I: nothing beside it, no PYTHONPATH; from another folder than the repository
        r = subprocess.run([sys.executable, "-I", self.pyz, "--version"], cwd=self.dir.name, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()),
                         (0, "Ascension-R community node " + community_node.version()), r.stderr)

    def test_a_name_that_does_not_fit(self):
        for name in ("x" * 25, "two\nlines"):
            r = subprocess.run([sys.executable, self.pyz, "--name", name], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 2)
            self.assertIn("--name", r.stderr)

    def test_a_port_that_is_taken(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(s.close)
        s.bind(("0.0.0.0", 0))
        r = subprocess.run([sys.executable, self.pyz, "--no-dht", "--no-upnp", "--port", str(s.getsockname()[1])],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 1)
        self.assertIn("cannot be used", r.stdout)
        self.assertNotIn("Traceback", r.stderr)

    def test_two_players_who_cannot_reach_each_other(self):
        async def run():
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
            s.close()
            env = dict(os.environ, PYTHONIOENCODING="ascii", PYTHONUTF8="0")    # a console without most letters
            flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {}
            node = subprocess.Popen([sys.executable, self.pyz, "--no-dht", "--no-upnp", "--port", str(port),
                                     "--name", "Example (Oslo)"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, **flags)
            lines, players, real = [], [], []
            until = nat_t.Routers.until
            out = ""
            try:
                for line in node.stdout:            # it hears from now on
                    out += line
                    if "players find it" in line:
                        break
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as x:     # a name it cannot write is answered too
                    x.settimeout(5)
                    x.sendto(mp_p2p.MAGIC + bytes([mp_p2p.V_JSON]) + json.dumps({
                        "t": "hello", "v": mp_p2p.PROTOCOL, "id": "c" * 16, "name": "\u4e00\u4e01"}).encode(), ("127.0.0.1", port))
                    self.assertEqual(json.loads(x.recv(2048)[5:])["name"], "community")
                    x.sendto(mp_p2p.MAGIC + bytes([mp_p2p.V_JSON]) + b'{"t":"bye","id":"cccccccccccccccc"}', ("127.0.0.1", port))
                for name in ("PlayerA", "PlayerB"):
                    n = mp_p2p.Node(name, lines.append, node_port=0, lan=False, dht=False, quick_wait=0.3,
                                    nodes=[("127.0.0.1", port)])
                    await n.start(sam_port=0, geo_port=0, sig_port=0)
                    real.append(n.t)
                    n.t = nat_t.Nat(n, True)
                    players.append(n)
                a, b = players
                met = await until(self, lambda: b.id in a.peers and a.id in b.peers and
                                  a.peers[b.id].via is not None and b.peers[a.id].via is not None, 25)
                self.assertTrue(met, "\n".join(lines))
                self.assertEqual(a.peers[b.id].via.name, "community")
                self.assertEqual([name for name, *_ in a.players()], ["PlayerB"])      # the node is no player
                self.assertEqual(a.players()[0][4], "Example (Oslo)")
                self.assertTrue(await until(self, lambda: a.community_nodes()[0][0] is not None, 5))
                ms, _, used, name, *_ = a.community_nodes()[0]
                self.assertEqual((used, name, len(a.community_nodes())), (True, "Example (Oslo)", 1))
                self.assertLess(ms, 1000)

                sa, sb = nat_t.search(11, "PlayerA"), nat_t.search(22, "PlayerB")
                a.start_search(sa)
                b.start_search(sb)
                self.assertTrue(await until(self, lambda: sa.conn.worlds() and sb.conn.worlds(), 15), "\n".join(lines))
                self.assertEqual(sa.conn.worlds(), sb.conn.worlds())

                u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                u.bind(("127.0.0.1", 0))
                u.setblocking(False)
                local = nat_t.Local("PlayerB", u.getsockname())
                b.srv.players["playerb"] = local
                b.srv.players["playera"].activated.add(local)
                a.relay_out(a.peers[b.id], "PlayerA", "PlayerB", b"game data")
                data = await asyncio.wait_for(asyncio.get_running_loop().sock_recv(u, 256), 5)
                u.close()
                self.assertEqual(data, nss.UDP_MAGIC + bytes([nss.U_RELAYED]) + nss.oid("PlayerA") + b"game data")

                # The service is stopped: it says goodbye, and ends without an error.
                if sys.platform != "win32":
                    node.send_signal(signal.SIGTERM)
                    self.assertTrue(await until(self, lambda: not any(p.name == "community" for p in a.peers.values()), 5))
                    self.assertEqual(node.wait(10), 0)
            finally:
                node.kill()
                out += node.communicate()[0]
                for n in players:
                    n.close()
                for t in real:
                    t.close()
            self.assertIn("carrying the game for nodes", out)
            self.assertIn("(??, ?)", out)
            self.assertNotIn("Traceback", out)
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
