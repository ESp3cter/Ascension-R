# Community nodes that anyone can run

A player behind a provider's shared address (CGNAT) found the others on the DHT and reached none: nobody open was online.
Two such players only meet over a node both reach. The `community` role was there since phase 7
(2026-11-22-multiplayer-phase7.md), for people with the repository. This makes it something to hand out.

- **One file.** `scripts/community_node.py` writes `Ascension-R-node.pyz` (47 KB): `mp_p2p.py community` with its imports
  and nothing of the game, the same bytes every time. `gowa.py package` puts it beside the zip, and
  `community-node.bat` beside the exe, for the Kit's Python.
- **Is the port reached?** `scripts/mp_reach.py` asks STUN servers with a second address (RFC 5780, CHANGE-REQUEST) to
  answer from there. Of 38 servers tried on 2026-12-29, 28 answered and 14 of those named another public address; 11 are
  in the list, 6 asked at a time. An answer from there proves it. None is no proof of the opposite: whether each of them
  does send from its other address could not be seen from here (this PC's router lets none in), so the log says NOT
  PROVEN. A hello from an address the node sent nothing to proves it too. The node announces itself either way.
- **Limits**, for a community node only: nodes at a time (400, 24 an address), its own messages (8 KB/s an address: a
  hello with a forged address had the list of nodes, up to some 5 KB, sent there), a pair's game data (64 KB/s), pairs
  (64). A player's node keeps what it had: 12 pairs, no rates.
- **The count of players.** A community node is on the DHT under the players' key, so that every version finds it, and
  counted as a player. It is now also under `ascension-r/community/1`, and `mp_status.py` takes those off
  (`community` in status.json says how many).
- **The log** has marks in place of addresses. SIGTERM (a service that stops) says goodbye, as Ctrl+C does.

## Runs

- tests/test_mp_community.py, on Windows (Python 3.15) and Linux (3.12): made-up STUN servers, the limits, and the file
  itself run as a process, with two nodes behind symmetric routers that meet, get one world and a datagram through it.
- Two real games on Windows and the file on Linux (WSL), each player's node allowed to reach that node alone: a match of
  two ran through it. 4.5 KB/s of data for the pair, both ways together, 65 datagrams a second: with UDP and IP headers
  6.3 KB/s in and as much out. Most in one second from one player: 3.7 KB.
- A carried datagram costs the node 3 to 6 us (Linux in WSL on this PC, 16 to 400 players): 64 pairs, 3% of a core.
- On this PC's connection (CGNAT) the check says NOT PROVEN, as it should.

Not tried: a machine that is really reachable, players on other networks through it, matches of more than two, Python
older than 3.12 (the syntax is checked for 3.9).

Next: the launcher's list of the community nodes it found, and a list on GitHub of those whose owners agree, for when the
DHT fails.
