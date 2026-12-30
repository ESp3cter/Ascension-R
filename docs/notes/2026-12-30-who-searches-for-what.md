# Who searches for what, and Quick Play with a chosen mode (#122)

A player searched twice, saw "Players online: 7, looking for a match: 0", and could not tell whether their own search
had reached anybody. It had: both are in their node's log. Someone else began to search 40 seconds after they stopped.

## The note on the search screen

`players.txt` has a line for every search that can meet ours, our own without a name:

    search	<quick or mode>	<mode>	<least>	<most players>	<name>

The note shows our own search only when that line is there, so once the node has it from the game. Below it are up to
four other players and what they look for. Both counts now take us in. The names of the modes are descriptions in the
launcher's language (One on one is the game's Bout of Honour), as the game's own are in the game's language.

## Quick Play and a chosen mode

Quick Play only met Quick Play, and a chosen mode only itself, though a game in Quick Play takes any mode it is given.
With one player of each kind online, both waited in vain. Now `mixed_world` (scripts/mp_p2p.py) lets players in Quick
Play fill up a chosen mode:

- only when more players get a match that way than with each kind for itself. Two in Quick Play and one for one on one
  stay as they were;
- the mode is always the chosen one. A node also refuses any other for a player who chose;
- it starts once everybody in it has searched for 5 seconds, and with fewer than the most the mode takes after 20;
- only between nodes that say `mix` in their search. A node up to 0.7.4 would lead a world it knows nothing of, and
  the others would wait for it.

40,000 made-up sets of 2 to 8 searches: none got fewer players into a match, and 21% more got one in all.

Two real games on this PC, each behind its own node: Bout of Honour chosen in one, Quick Play in the other. Both were
in one world 5 seconds after Quick Play was pressed, and the match started.

Not tried: over the internet, with more than two real games, and `mode = host`, whose matchmaker (scripts/mp_sam.py)
still keeps the two kinds apart.
