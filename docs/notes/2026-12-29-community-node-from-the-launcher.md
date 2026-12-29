# A community node from the launcher

The Multiplayer tab has "Make this PC a community node" (`online.community`, off) and "Your node's name"
(`online.community_name`). Until now it took a server, or a bat file in the download's folder.

- It is a second node in the process of the player's (`scripts/mp_node.py auto --community --community-name=...`), on a UDP
  port of its own, 36104, for 24 pairs. It runs as long as that one: while the launcher or the game is open on Auto. A
  port that is taken stops nothing but itself.
- It is not up at first: nothing of it goes on the DHT, it takes no player in, and the player's node beside it does not
  go to it. The router is asked for the port, then the check of 2026-12-29-community-node.md says whether the internet
  reaches it. Only then is it given out. The check is made again every hour; two in a row that get nothing through (a
  minute apart) take it down, with a goodbye to the players on it. No server answering at all says nothing, and leaves it.
  While it is not up the check is made every five minutes, so a port opened by hand is noticed.
- `players.txt` has a line `mine <state> <players> <pairs> <port>`: checking, open, closed, shared (the router's own
  address outside is a private one, or not the one the servers saw: another NAT is in front of it), unknown (no server
  answered), taken. The tab says each in words, with what to do about it.
- The two nodes of one PC see each other at 127.0.0.1. That address was told to other players, who then tried their own
  PC. A node now says in its hello where the internet sees it (`pub`), and a node that sees it at an address of its own PC
  or network tells the ones outside that one, or the port its router forwards. That also mends a player in the same home
  as a community node. The two leave each other's address outside alone, so they do not go around by the router.
- The addresses of its players stay out of `online\node.log`, as in the log of a node on a server.

Tried: see tests/test_mp_community.py (AtHome): up once reached, down when it is no more, another NAT, no server, what
others are told. With the launcher on this PC, which is behind two routers and a provider's shared address, asking the
real servers: "shared" within five seconds, nothing given out. Not tried: a home the internet does reach.
