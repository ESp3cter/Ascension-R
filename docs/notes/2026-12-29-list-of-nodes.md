# The community nodes in the launcher

The Multiplayer tab showed one list of players, and nothing of the nodes they came over. Under Online now there is now a
list of the community nodes: the name, how far (ms there and back), how many players are on it, and "in use" when a
player goes through it. A player reached through another node has that node's name: "through Anna (Oslo)".

- A community node gets its name from `--name`, 24 letters at most, and says it with the number of its players in its
  hello and in every ping (`title`, `players`). Its `name` stays "community": that is how nodes up to 0.7.3 tell it from a
  player.
- It counts the players it reaches itself and that answer; not other community nodes, and not players it only reaches
  over another node.
- A node up to 0.7.3 says neither: the launcher shows it without a name, and counts the players it told us of, and us.
- What a node says is not trusted: one line, printable letters, 24 of them; a count from 0 to 9999, or it counts as none
  said. A name proves nothing about who runs the node, and the tab says whose word it is. The address is not shown.
- `players.txt` has a line `node <ms> <players> <used or -> <name>` for each, after the `me` line, and the name of the
  node between as a sixth field of a player's.

There is nothing to choose: a node is no room with its own players. A player's node keeps in touch with every node it
finds, and goes through the quickest where it needs one (2026-12-29-far-node-between.md).

Tried: old and new together on this PC (a node from before with a new launcher's node and one of 0.7.3, and the same
with a new node): all meet (a node that starts after the players is found at their next try, half a minute later), 0.7.3 does not take the node for a player. The tab as pictures, in English, Indonesian and
Russian, and in the Retro style. Not seen yet with a node on the internet that has a name.
