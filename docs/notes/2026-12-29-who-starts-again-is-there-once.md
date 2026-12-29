# A player who starts again is there once

A picture in issue #122 has one player twice in the list of those online: reached itself, and heard of from another node.
The list and the count over the match search were one too high.

A node's id is made at its start, so a launcher or game opened again is another node. What was left of the old one:

- after a goodbye, in what other nodes had told of it, until they told again (every 20 s);
- after an end without one (a crash, the PC switched off), here for the 60 s a node may be quiet, and in what others tell
  for 20 s more.

Three nodes on this PC, the third started again, how long the list had it twice: 15 s after a goodbye, 77 s without one.
Now not at all, also with 30 s between the end and the new start.

- A goodbye takes the node out of what the others told, and what they still tell of it is not taken for two minutes.
- When a node comes with the name of another one, that one is asked for an answer, and does not count until it does.
- Of the nodes with one name each that answers counts, for two players can have the same online ID. When none does, one
  counts. With our own online ID only one that answers does: the rest is what is left of ourselves.

Only the list and the count change, and the introductions to a node that left. The messages are the same, so it works
with older versions, whose own lists stay as they were. Not seen between real players yet.

A player who ends without a goodbye and does not come back is still listed for up to 80 s.
