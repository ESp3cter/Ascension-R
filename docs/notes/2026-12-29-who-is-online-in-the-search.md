# Who is online, over the game's match search

Issue #122: the game says "Searching for match" and nothing of how many there are to find; the launcher does, behind it.

While our node's state is "searching" (the first line of `players.txt`), port/game_menu.cpp shows a note at the left edge,
two thirds down: players online, how many of them look for a match, and how many have another region's game (#80), which
are not in the first number. It is read once a second, on the menu's thread, only with `online.mode` on `auto`, and it is
there with `system.game_menu` off too. The menu takes its place while it is open.

The renderer has one panel, in the middle of the left edge. The note is a picture with a clear part over it, which brings
it down with no change to the renderer.

Seen with a real game, its own node and three made-up players on this PC (EU disc, 1920x1080): the numbers follow the
players, the menu opens over it and it comes back, and it goes when the lobby is left. The first search after a start
shows it some 15 s late: the game says "Searching" while it still tests its connection, before it speaks to the
matchmaker, and the node knows nothing of it until then.

Not seen: a wide monitor, a 4K window, and a match found with it up.
