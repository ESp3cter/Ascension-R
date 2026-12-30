# Never matched: old multiplayer patches, not the region (2026-12-30)

Issue #80 again. Two reports made with 0.7.4 after a match of four: an EU disc and the US disc whose player was never
matched on 0.7.2 ([2026-12-29-two-regions-online.md](2026-12-29-two-regions-online.md)). Both games now sent 2A5752D1, and
the US disc's `archives.txt` was the same as the day before. The Asian disc of #122 sends 2A5752D1 as well.

What was different: before a clean install, the US game opened these, and since then it has not.

    /dev_hdd0/game/BCUS98232-DATA/USRDIR/DCDS/patch-MP/DC/PS3_BE/WAD_R_PERM_MP.DCB
    /dev_hdd0/game/BCUS98232-DATA/USRDIR/DCDS/patch-MP/DC/PS3_BE/WAD_R_SPARTANAVS.DCB
    /dev_hdd0/game/BCUS98232-DATA/USRDIR/DCDS/patch-MP/WAD/PS3_BE/DEPENDENCYGRAPH.IFF

DCDS was Sony's service for news and patches of the multiplayer data. What it had sent stays in the game's data folder,
and comes along with a `dev_hdd0` from a PS3 or RPCS3.

## What the number is made of

The code at 0x0034B850 hashes twelve words: four constants, one word each of six tables (Levels, Shortcuts, GameModes,
Scoring, Tables and Variables .bin), the hash of a text put together at 0x00361668, and a 0. The text is
`%s%c%d.%d`: the game's version (01.12), a letter, a build number, and **the version of DATA-MP** that
`DCDS/dcds/dcds_versions.txt` gives. The disc's is 1.

Tried here with the EU disc:

| `dcds_versions.txt` | `patch-MP` | number sent |
|---|---|---|
| DATA-MP 1 | none | 2A5752D1 |
| DATA-MP 1 | a `WAD_R_PERM_MP.DCB` with one bit changed | 2A5752D1, though the game opens the file |
| DATA-MP 9 | not read | DAE8A536 |
| DATA-MP 9 | the changed file, with the change below | 2A5752D1 |

So the version alone keeps a game from the others. The `.DCB` files do not count, but the game would play with other
item data than the others.

## What changed

- When the game's data has either of the two, the game gets a DCDS folder of ours, `DCDS-Ascension-R` beside the old one,
  and makes its files there as at a first start (`own_dcds` in main.cpp; `PS3_VFS_REDIRECT` in ps3recomp's
  `runtime/syscalls/vfs_mods.h`). The old folder stays as it is. The log says so.
- `BUILDS` in mp_p2p.py has the one number for the three discs. Nodes up to 0.7.4 say 0AFEDA40 for a US disc that has not
  searched yet: not taken as an answer, unless its game searches with it.
- What the game said last is kept in `online\game-data.txt`. `build.txt` may hold the number of the old patches.
- The list and the note in the game say "other multiplayer data" in place of "another region's game".

## Not known

- The version that player's game had. 0AFEDA40 was not worked out from a version number here; the build number in the
  text is not known.
- What Sony's last patches changed. The discs at 1.12 play without them.
- A player on 0.7.4 or older with such leftovers is still met by nobody, until they update or remove the folder.
