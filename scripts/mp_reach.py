#!/usr/bin/env python3
"""Whether anyone on the internet reaches a UDP port of this machine: for a community node (mp_p2p.py), which is of use
only then (docs/COMMUNITY_NODE.md).

Asked of public STUN servers that have a second address (RFC 5780): each says where it sees the port from, and is asked
to answer once more from its other address, which this machine never sent anything to. That answer coming in proves that
the router and the firewall let anyone in. None coming proves nothing for sure: a server may name another address and
not send from it, so several are asked and the word for it is "not proven".
"""
import asyncio
import ipaddress
import os
import random
import socket
import struct

COOKIE = 0x2112A442
ASK, ANSWER = 0x0001, 0x0101
CHANGE_REQUEST, CHANGED_ADDRESS, XOR_MAPPED, OTHER_ADDRESS = 0x0003, 0x0005, 0x0020, 0x802C
# Each named another public address on 2026-12-29.
SERVERS = tuple((h, 3478) for h in (
    "stun.voipgate.com", "stun.dus.net", "stun.easybell.de", "stun.epygi.com", "stun.mixvoip.com", "stun.m-online.net",
    "stun.t-online.de", "stun.solnet.ch", "stun.nfon.net", "stun.voip.aebc.com", "stunserver2025.stunprotocol.org"))
ASKED = 6                   # of them, any, at a time
TRIES, WAIT = 3, 1.0        # a datagram may be lost


def question(t, change=False):
    body = struct.pack(">HHI", CHANGE_REQUEST, 4, 6) if change else b""     # 6: another address and another port
    return struct.pack(">HHI", ASK, len(body), COOKIE) + t + body


def is_answer(data):
    return len(data) >= 20 and struct.unpack(">H", data[:2])[0] == ANSWER and data[4:8] == struct.pack(">I", COOKIE)


def address(v, xor=False):
    if len(v) < 8 or v[1] != 1:     # IPv4
        return None
    port, ip = struct.unpack(">HI", v[2:8])
    if xor:
        port, ip = port ^ (COOKIE >> 16), ip ^ COOKIE
    return socket.inet_ntoa(struct.pack(">I", ip)), port


def read_answer(data):
    """(this port as the server sees it, the server's other address), each None when it does not say."""
    seen = other = None
    end, i = min(len(data), 20 + struct.unpack(">H", data[2:4])[0]), 20
    while i + 4 <= end:
        kind, n = struct.unpack(">HH", data[i:i + 4])
        v = data[i + 4:i + 4 + n]
        if kind == XOR_MAPPED:
            seen = address(v, True)
        elif kind == OTHER_ADDRESS or (kind == CHANGED_ADDRESS and other is None):
            other = address(v)
        i += 4 + (n + 3) // 4 * 4
    return seen, other


class Reach:
    """send(data, addr) is the socket the question is about; it passes the answers (is_answer) to received."""

    def __init__(self, send, servers=SERVERS, private=False):
        self.send, self.servers, self.private = send, servers, private      # private: servers on this machine (tests)
        self.pending = {}

    def received(self, data, addr):
        f = self.pending.get(data[8:20])
        if f is not None and not f.done():
            f.set_result((data, addr[:2]))

    async def ask(self, addr, change=False):
        t = os.urandom(12)
        f = self.pending[t] = asyncio.get_running_loop().create_future()
        try:
            for _ in range(TRIES):
                try:
                    self.send(question(t, change), addr)
                except OSError:
                    return None
                done, _ = await asyncio.wait([f], timeout=WAIT)
                if done:
                    return f.result()
            return None
        finally:
            del self.pending[t]

    async def resolve(self, host, port):
        try:
            infos = await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(
                host, port, family=socket.AF_INET, type=socket.SOCK_DGRAM), 5)
            return infos[0][4][:2]
        except (OSError, asyncio.TimeoutError):
            return None

    async def check(self):
        """(proven, the addresses this port was seen at, how many servers were asked for an answer from another)."""
        servers = random.sample(self.servers, min(ASKED, len(self.servers)))
        at = list(dict.fromkeys(a for a in await asyncio.gather(*(self.resolve(h, p) for h, p in servers)) if a))
        seen, able = [], []
        for a, got in zip(at, await asyncio.gather(*(self.ask(a) for a in at))):
            if got is None:
                continue
            here, other = read_answer(got[0])
            if here and here not in seen:
                seen.append(here)
            if other and other[0] != a[0] and (self.private or ipaddress.ip_address(other[0]).is_global):
                able.append(a)
        asked = {a[0] for a in at}
        back = await asyncio.gather(*(self.ask(a, True) for a in able))
        return any(got is not None and got[1][0] not in asked for got in back), seen, len(able)
