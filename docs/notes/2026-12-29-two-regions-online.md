# Online together, never in one match: two regions' games

**Wrong, see [2026-12-30-old-multiplayer-patches.md](2026-12-30-old-multiplayer-patches.md):** the regions' discs have the
same multiplayer data. That player's game had loaded old patches of Sony's server.

Issue #80, a report made with 0.7.2. A player saw two others in the launcher's list, both looking for a match in the
mode they looked for too, and in 23 searches was never offered a world. The node's log has no proposal in it, and the
ways to both players were fine.

The first eight bytes a game sends its matchmaker are a hash of its multiplayer data and 80000817
(2026-11-22-multiplayer-phase1.md), and only equal ones are put together:

    BCES01741 (EU disc)   2A5752D1    this PC, and every report of an EU disc in #80
    BCUS98232 (US disc)   0AFEDA40    all 12 sign-ins of that report

So an EU and a US player never meet, and nothing said so.

## What changed

- The node keeps its own game's build: from its searches (`online\build.txt`, with the title id), or, before the
  first one, from `BUILDS` in mp_p2p.py. It tells it in its hello, in a ping when it changes, and with what it says of
  other nodes. A node of 0.7.2 or older says it only by searching, and is marked from then on.
- `players.txt` has `other` at the end of such a player's line; the Multiplayer tab says "another region's game, no match
  together", and the log says it where the search is first heard.
- A report of a US or Asian disc has `multiplayer-files.txt`: each file of the archives multiplayer plays from, by the
  MD5 of its name, with its sizes and a checksum: of its packed bytes up to 64 KiB, else of the sizes of its packed
  blocks. 2,763 files, 107 KB of text, 15 MB read.

## Not known

- What the hash covers. It is no common checksum of one file and is stored in none of them (each file of the EU game's
  multiplayer archives unpacked and looked at).
- Whether the two could play together. By archives.txt the language archives both discs have are the same, and
  MULTIPLAYER, MP-RESOURCES and the TPPS ones differ by a few KB. The next US report's list says in which files.
- The Asian disc's and the digital release's hashes: no report has them.
