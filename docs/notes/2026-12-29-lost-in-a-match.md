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

So the limit is the one in our MatchConfig. One player is the host: the first of the world's list, which on Auto is the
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

With 0.7.1 on one side, the first and the fourth come back too; the others do not. Everyone should have the new version.

## What the log says now

"no game data of X for 1.5 s: asking its node", then either "the node of X answers, its game sends nothing" (X's game stands
still or is gone) or "does not answer", and "now through node Y, in the match" when another way was found.

## Open

- Why the reporter's player went silent: only that player's log can say.
- The host is picked by node id. One that the others reach only through a third player can be it.
- Three and more real games, and other networks than this PC's.
