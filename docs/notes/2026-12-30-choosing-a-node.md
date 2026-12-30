# Choosing a community node, and finding it sooner

The list of 2026-12-29 left nothing to choose. Two things came up since: someone who runs a node wants to use it, and
its owner opened the launcher three times, for 6 to 16 seconds, and never saw it: the look-up on the DHT takes up to half
a minute, and the list said "None found yet" from the first second.

- **Kept nodes.** `online/nodes.json` holds the last 8 community nodes that answered (address, name, when; 14 days). A
  node says hello to them as it starts, four times in 15 seconds. Only addresses that answered as a community node get
  in. With the DHT off nothing is kept or used.
- **The look-up.** `look` in `players.txt` while the first one is under way, 90 s at most.
- **The choice.** `online/node-choice.txt`, `address:port`, written by the launcher and read once a second: the node has
  not to start again, and the game's node reads the same file. By address: a node's id is made at each start, and its
  name is whatever its owner types.
- **Both directions.** Each side picks its own way, so a choice alone would have moved only what one sends. `hello` and
  `ping` therefore carry `pick`, the id of the chosen node while it is there. Either side's choice counts for the pair;
  with two, the one of the player whose node id is lower, so both come to the same one. It must be a community node, reach
  the other player, and take at most 800 ms there and back (the game puts a player out at 1000).
- **Not in a match.** There the way changes only when it is lost, as before.
- A version up to 0.7.4 ignores `pick`: its own data goes on through the node it takes. Community nodes need no update.
- A hello that came through another node used to move our way to that node, which undid a choice until the next look; the
  way stays now while it is good.
- Community nodes all have the same internal name, and one coming made the others doubted until their next answer, as if
  one player had started again. They are left out of that.
