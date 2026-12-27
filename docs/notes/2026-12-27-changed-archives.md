# A black screen from an archive that was rebuilt (2026-12-27)

Issue #113, 0.6.2 with the US disc: a black screen at every start. The window opens and frames go on, but the loading
stops 0.5 s in, after `WAD_R_PERM.DCB`. Then come three reads of address 0 in `func_003F7F4C`, the WAD loader: a piece
that goes to video memory with no texture before it (`0x9B2068` is empty). In every other report `EdgeWatchdog` starts
within 4 s; here never.

`R_PERM.WAD` is in `RESOURCES.PSARC`. The log has the bytes the game reads of each archive's table of contents:

| `RESOURCES.PSARC` | table read |
|---|---|
| #113 | 141,900 |
| the EU, US and Asian discs and the US digital release, 15 reports | 141,924 |

The table has 2 bytes for each packed block, so 24 bytes less is most likely 12 blocks less: an archive rebuilt with a
smaller file. That it causes the black screen is a conclusion; the file was not seen.

## What the launcher does now

The EU disc and the US digital release have a list with every file's size and checksum. The US and Asian discs have none
(no copy to make one from), and only the first four bytes of an archive were looked at. Now, for those two:

- An archive shorter than its table says is refused, as with a list: `Files not as the disc has them`.
- An archive whose table is not as long as the game's own (`port/archive_tables.inc`, the same in the logs of two players
  for the US disc, of one for the Asian) gets a warning, and the game can still be started: it may be a mod that works.
- A problem report has `archives.txt`: each archive's size, table and the checksum of its ends. One from a whole US disc
  is enough to make its list.

An archive changed without changing its table's length still passes, and the language archives' tables are not known.
