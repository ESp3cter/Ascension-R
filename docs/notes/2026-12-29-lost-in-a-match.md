# Matches that end when one player's data stops (#80)

A report from 0.7.1: four players play, but some matches end with an error in the middle. In two of the five in its log
no game data came from one player for 11 s, and the game closed the match while the others' data still came in.

## What the game does

Two games on this PC (`mp_local.py --two --relay`), their data cut for a while in the signaling server's relay:

| `GameMeshReceiveTimeOutSecs` | away | |
|---|---|---|
| 10 (up to 0.7.1) | 7 s | the match goes on |
| 10 | 16 s | ends after 11 s: "The connection to the host was lost", 13:102:3:0:0 |
| 20 | 16 s | the match goes on |
| 20 | 27 s | ends after 21 s, the same way |

So the limit is the one in our MatchConfig. One player is the host: the first of the world's list, which on Auto was the
node with the lowest id, so anyone. When the host is lost, the match ends for everybody else. When another player is
lost, the host's game says "player 1 left" and takes them out; whether three or more then play on is untested.

A player who quits says so, and nobody waits. The limit counts for a crash and for a lost connection.

## What was wrong with the node

`mp_p2p.py` asked the others for an answer every 15 s, gave one up after 60, and never one of the match. So a way that was
lost during a match stayed lost: the node between ended without a goodbye, or a router dropped the way. The game had
given up long before.

- **A lost way is replaced.** 1.5 s without game data and the player's node is asked for an answer the way we go to it. None
  in 1 s, and it is asked through every node that carries and at every address known of it. What comes in one way does
  not prove the other direction, so a way is taken after question, answer and answer to that (`way` messages, n 0 to 2).
  Through a node between, the three go as the game's data does: a node that already carries 12 games passes messages on
  and refuses the data, and says nothing of it. This holds in the lobby between two matches too, for as long as our game
  keeps its connection to the other. A question is answered even when our own match is over.
- **The host is the player the most others reach straight**, as far as the leader knows from what the nodes tell each
  other; the leader itself among equals. Only the order in the world changes, which 0.7.1 takes as well.
- **Two networks between two players** (a LAN and a VPN, say): each side followed the address the other's last message came
  from, both changed at once, and so on for ever, with the game's data dropped in between. In a match the way is proven
  as above; outside one the node with the higher id holds on to its address. Data is taken from any address the player's
  node has been heard at.
- **20 s instead of 10** in `online/tss/MatchConfig.json` (`GameMeshReceiveTimeOutSecs`; `MeshDisconnectBufferTime` stays one
  above it). A router that dials in again takes longer than 10. Those who wait for a player whose game crashed wait 10 s more.
  Each player's game goes by its own limit, so one still on 0.7.1 gives up after 10.
- **`node.log` goes on** after the runs before (the last 128 KB). The launcher starts a node of its own when the game has
  ended, which cut the match's log away before the report was made.

`tests/test_mp_match.py`, the longest either player's data stays away:

| what is lost | 0.7.1 | now |
|---|---|---|
| the node between, without a goodbye | for good | 2.6 s |
| the straight way, both directions | for good | 2.7 s |
| the straight way, one direction | for good | 2.6 s |
| the straight way, with a second network | for good | 2.7 s |
| the port, to a new one | 0.1 s | 0.1 s |
| the node between, in the lobby after a match | for good | 2.6 s |
| the place at the node between | for good | 2.6 s |

Two real games behind two real nodes, with two more nodes between, and the second player as the host: the match started,
the straight way was cut, both went on through a node between 3 s later, and the match was still on a minute after.

With 0.7.1 on one side, the first and the fourth come back too; the others do not. Everyone should have the new version.

## What the log says now

"no game data of X for 1.5 s: asking its node", then either "the node of X answers, its game sends nothing" (X's game stands
still or is gone) or "does not answer", and "now through node Y, in the match" when another way was found.

Since 2026-12-31 also how the line to each player is, once a minute while the games are connected and once more at the
end (`Line` and `lines()` in `scripts/mp_p2p.py`):

    the match, 60 s: Roland, straight: 94 ms there and back, at most 310; 60/s in, longest gap 744 ms at 02:41:07; 35/s
    out, longest gap 60 ms; 12 of 3600 lost on the way in; this node at most 16 ms late

- "there and back": the middle of the answers to a question every 2 s, and the slowest. An answer after 5 s is none.
- "in" and "out": the game's datagrams, one a frame, so also how many frames a second each game makes. A gap out is our
  own game standing still; a gap in with none out at the other side is the line.
- "lost": the other node says with its question how many it has sent. Both need this version for it; the delay is there
  with 0.7.4 and 0.7.5 at the other side too.
- Two games that reach each other themselves, as on one PC, do not send through the nodes: the line says so and has only the
  delay.
- "late": how long the node itself had to wait for the processor.

A game that makes few frames is not behind because of it: with one of two games here held to 20 frames a second, it read
all 38 to 60 datagrams a second of the other as they came, in the lobby and in the arena.

## Open

- Why the reporter's player went silent: only that player's log can say.
- How steady or how fast a player's line is does not count for the host.
- Three and more real games, and other networks than this PC's.

## Quick Play on Auto split groups up

Found while reading the rest. The node tried smaller groups as soon as the whole one fitted no mode: three players who
pressed Quick Play together always became a match of two (FVS2 or THUN2) and one left over, whatever modes their games
suggested (343 of 343 mixes), and four did so in 400 of 2401. Now nothing starts in the first 5 s, the whole group comes
first, three take FFR4 (3 to 4 with our playlist), and a smaller group only starts after the 20 s a mode waits to fill
up. Two still start after 5 s, so a friend who comes later than that is left out. Those who choose a mode themselves are
matched as before.

## A node that hears nothing any more

CI (Python 3.12.10) failed where this PC did not: a node got nothing from anyone after the other player's port had
closed. Windows reports a datagram that found nobody at its port as an error of the next receive, and asyncio of some
Pythons then stops receiving for good. The Kit's Python up to 0.4.6 (3.14.3) does: one player who left over a LAN, or a
router that says so, and the node was deaf until the game was started again. The one since 0.5.0 (3.14.9) goes on
receiving. The node's sockets are now told not to report it (`keep_hearing`), whatever the Python, as the game's own
socket has been since 0.5.0.

## Two players with one name

The runtime finds players by their online ID, so no world takes two with the same one, and neither was told: each saw the
other online and never met them. The node now writes `twin` at the end of its line in `players.txt`, and the launcher
says it in the Multiplayer and Play tabs. Only a node that said hello itself counts: after a crash the player's own last
node is still heard of from others for about a minute.
