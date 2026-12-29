#!/usr/bin/env python3
"""scripts/mp_p2p.py: a way between two players that is lost during their match (#80).

Four nodes on 127.0.0.1, two of them (R, S) only between the players' (A, B). Both players' games send data all the
time; then a way is cut, and the data must come in again well before the game gives the other player up (10 s and more,
MatchConfig.json). A cut is made in front of the nodes' sockets: what a node sends to an address in its list is lost.

Usage:
    python tests/test_mp_match.py
"""
import asyncio
import importlib.util
import os
import socket
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "ps3recomp" / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import mp_p2p  # noqa: E402
from test_mp_nat import Local  # noqa: E402

AT_MOST = 5.0        # the longest the data of either player may stay away


class Wire:
    """A node's socket with a list of the addresses, or ports at any address, it does not get through to."""

    def __init__(self, t):
        self.t, self.cut = t, set()

    def sendto(self, data, addr):
        if addr not in self.cut and addr[1] not in self.cut:
            self.t.sendto(data, addr)

    def __getattr__(self, name):
        return getattr(self.t, name)


class Match:
    """R, S, A and B, with A and B in a match: each one's game data to the other every 50 ms."""

    def __init__(self, through, b_module=mp_p2p):
        self.through, self.b_module, self.lines = through, b_module, []

    async def __aenter__(self):
        self.nodes = []
        for name in ("R", "S", "PlayerA", "PlayerB"):
            module = self.b_module if name == "PlayerB" else mp_p2p
            n = module.Node(name, lambda t, name=name: self.lines.append("%s %s" % (name, t)), node_port=0, lan=False,
                            dht=False)
            await n.start(sam_port=0, geo_port=0, sig_port=0)
            n.t = Wire(n.t)
            n.gossip = lambda p: None
            n.at = ("127.0.0.1", n.port)
            self.nodes.append(n)
        self.r, self.s, self.a, self.b = self.nodes
        for n in (self.a, self.b):
            for c in (self.r, self.s):
                n.contact(c.at)
        if self.through is None:
            self.a.contact(self.b.at)
        else:                       # the two do not reach each other
            self.a.t.cut.add(self.b.port)
            self.b.t.cut.add(self.a.port)
        want = 3 if self.through is None else 2
        for _ in range(100):
            if all(len(n.peers) >= 2 for n in self.nodes) and len(self.a.peers) == len(self.b.peers) == want:
                break
            await asyncio.sleep(0.05)
        self.box, self.got, self.gap, self.sending = {}, {}, {}, set(("PlayerA", "PlayerB"))
        for me, other in ((self.a, self.b), (self.b, self.a)):
            if self.through is not None:
                q = me.peers[other.id] = (self.b_module if me is self.b else mp_p2p).Peer(other.id, None)
                q.name, q.via, q.public = other.name, me.peers[getattr(self, self.through).id], other.at
                q.ways = isinstance(other, mp_p2p.Node)
            u = self.box[me.name] = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            u.bind(("127.0.0.1", 0))
            u.setblocking(False)
            mine = me.srv.players[me.name.lower()] = Local(me.name, u.getsockname())
            me.enter_world(1, b"", [{"id": n.id, "name": n.name, "p2p": 3658} for n in (self.a, self.b)], 4)
            theirs = me.srv.players[other.name.lower()]
            theirs.activated.add(mine)
            mine.activated.add(theirs)
        self.tasks = [asyncio.ensure_future(f(me, other)) for me, other in ((self.a, self.b), (self.b, self.a))
                      for f in (self.play, self.listen)]
        await asyncio.sleep(0.5)
        self.gap = {}
        return self

    async def play(self, me, other):
        while True:
            if me.name in self.sending:
                me.srv.players[other.name.lower()].relayed_from(me.srv.players[me.name.lower()], b"data", None)
            await asyncio.sleep(0.05)

    async def listen(self, me, other):
        loop = asyncio.get_running_loop()
        while True:
            await loop.sock_recv(self.box[me.name], 256)
            now = time.monotonic()
            self.gap[me.name] = max(self.gap.get(me.name, 0.0), now - self.got.get(me.name, now))
            self.got[me.name] = now

    def away(self, name):
        """The longest its data was away, the time since the last included."""
        return max(self.gap.get(name, 0.0), time.monotonic() - self.got[name])

    async def __aexit__(self, *_):
        for t in self.tasks:
            t.cancel()
        for n in self.nodes:
            n.close()
        for u in self.box.values():
            u.close()


class LostWays(unittest.TestCase):
    b_module = mp_p2p

    def play(self, through, lose, seconds=7.0):
        async def run():
            async with Match(through, self.b_module) as m:
                self.assertEqual(sorted(m.got), ["PlayerA", "PlayerB"], "\n".join(m.lines))
                await lose(m)
                await asyncio.sleep(seconds)
                away = {k: round(m.away(k), 1) for k in ("PlayerA", "PlayerB")}
                if os.environ.get("SHOW"):
                    print(self._testMethodName, away)
                return m, away
        return asyncio.run(run())

    def back(self, m, away, moved=True):
        self.assertLess(max(away.values()), AT_MOST, "%s\n%s" % (away, "\n".join(m.lines)))
        self.assertGreater(max(away.values()), 0.9 if moved else -1)     # it was lost at all

    def test_the_node_between_ends_without_a_goodbye(self):
        async def lose(m):
            for n in (m.a, m.b):
                n.t.cut.add(m.r.port)
        m, away = self.play("r", lose)
        self.back(m, away)
        self.assertEqual(m.a.peers[m.b.id].via.id, m.s.id)

    def test_a_way_lost_in_the_lobby_after_a_match(self):
        """The match is over and the two games stay together for the next one."""
        async def lose(m):
            for n in (m.a, m.b):
                n.set_playing(False)
            for n in (m.a, m.b):
                n.t.cut.add(m.r.port)
        m, away = self.play("r", lose)
        self.back(m, away)

    def test_the_node_between_has_no_place_for_the_game(self):
        """It goes on carrying the nodes' messages, so they answer each other."""
        async def lose(m):
            m.r.carrying_games = {(str(i), ""): time.monotonic() + 100 for i in range(mp_p2p.RELAY_PAIRS)}
        m, away = self.play("r", lose)
        self.back(m, away)
        self.assertEqual(m.a.peers[m.b.id].via.id, m.s.id)
        self.assertEqual(len(m.s.carrying_games), 1)

    def test_the_other_ones_match_is_over(self):
        """B's game has left, A's node still takes the match for on; B's router gives it another port."""
        async def run():
            async with Match(None) as m:
                m.b.set_playing(False)
                m.b.srv.players["playera"].activated.clear()
                m.b.srv.players["playerb"].activated.clear()
                old = m.b.t
                t, _ = await asyncio.get_running_loop().create_datagram_endpoint(
                    lambda: type(old.t.get_protocol())(m.b), local_addr=("127.0.0.1", 0))
                m.b.t, new = Wire(t), t.get_extra_info("sockname")[:2]
                old.close()
                for _ in range(30):
                    m.b.to_all(t="ping", state="lobby")
                    await asyncio.sleep(0.1)
                self.assertEqual(m.a.peers[m.b.id].addr, new, "\n".join(m.lines))
        asyncio.run(run())

    def test_the_straight_way_is_lost(self):
        async def lose(m):
            m.a.t.cut.add(m.b.port)
            m.b.t.cut.add(m.a.port)
        m, away = self.play(None, lose)
        self.back(m, away)
        self.assertIsNotNone(m.a.peers[m.b.id].via)

    @unittest.skipUnless(mp_p2p.local_addresses(), "this PC is on no network")
    def test_another_address_of_the_same_player_is_taken(self):
        """The two are on one network as well. Each side finds the other there on its own, and it stays so."""
        async def lose(m):
            m.a.t.cut.add(m.b.at)
            m.b.t.cut.add(m.a.at)
        m, away = self.play(None, lose)
        self.back(m, away)
        self.assertIsNone(m.a.peers[m.b.id].via, "\n".join(m.lines))
        self.assertLess(sum(" now at " in x for x in m.lines), 6, "\n".join(m.lines))

    def test_the_straight_way_is_lost_in_one_direction(self):
        """B gets nothing from A any more; A hears B as before and cannot know."""
        async def lose(m):
            m.a.t.cut.add(m.b.port)
        m, away = self.play(None, lose, 9.0)
        self.back(m, away)
        self.assertIsNotNone(m.a.peers[m.b.id].via)

    def test_a_players_router_gives_it_another_port(self):
        """What A sends to B's old address is lost; B sends from a new one."""
        async def lose(m):
            old = m.b.t
            t, _ = await asyncio.get_running_loop().create_datagram_endpoint(
                lambda: type(old.t.get_protocol())(m.b), local_addr=("127.0.0.1", 0))
            m.b.t, m.new = Wire(t), t.get_extra_info("sockname")[:2]
            old.close()
            m.sending.discard("PlayerB")        # A's data finds nobody there first, and Windows tells A so
            await asyncio.sleep(0.2)
            gone = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)     # (asyncio may still hold the one it closed)
            gone.bind(("127.0.0.1", 0))
            addr = gone.getsockname()
            gone.close()
            for _ in range(5):
                m.a.t.sendto(b"x", addr)
                await asyncio.sleep(0.02)
            m.sending.add("PlayerB")
        m, away = self.play(None, lose)
        self.back(m, away, moved=False)

    def test_a_game_that_stands_still_changes_nothing(self):
        async def lose(m):
            m.sending.discard("PlayerB")
        m, away = self.play("r", lose, 4.0)
        self.assertEqual(m.a.peers[m.b.id].via.id, m.r.id, "\n".join(m.lines))
        self.assertEqual(sum("its game sends nothing" in x for x in m.lines), 1, "\n".join(m.lines))
        self.assertFalse(any("does not answer" in x for x in m.lines), "\n".join(m.lines))


if os.environ.get("OTHER_MP_P2P"):      # B's node from another version's file
    spec = importlib.util.spec_from_file_location("other_mp_p2p", os.environ["OTHER_MP_P2P"])
    LostWays.b_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(LostWays.b_module)

if __name__ == "__main__":
    unittest.main()
