# A search of ten minutes, the game's cache, and the Asian disc's other pressing

All three from one report of the Asian disc (issue #122, 0.7.3).

## The search

"An error occurred while searching for a match" (2:86:2:3:0) comes when nobody was found within MatchConfig's
`SAMTotalSearchTime`, 120 s from the connection to the matchmaker. With few players online that is most searches.
`online/tss/MatchConfig.json` says 600 now. A test game (nobody else to find) was still searching after 156 s; the 600 s
were not waited out.

The Asian disc's multiplayer data has the EU disc's hash (2A5752D1), so the two are matched with each other.

## The game's cache

The game keeps up to 2 GB of the disc's archives in `/dev_hdd1/cache/<id>/fios` (here `vfs\cache\<id>\fios`): `cache.idx`,
and `cache.dat` with a header of 512 bytes and 32,000 pieces of 64 KB. It does not check what it reads from there. The
reporter had no sound in single player and a black screen on leaving a level; neither came up here with their settings,
with and without multiplayer before it. With a copy of the cache made wrong (`PS3_HDD1_ROOT` to the copy):

| the copy | what happened |
|---|---|
| the pieces that hold `HECA.PSARC`'s `.STREAMS`, over with noise | no sound from the load on, and the loading screen never ends |
| an index from another day's cache | the game closes at its start |
| an empty folder | sound, and the main menu after leaving; the game makes the cache again |

So a broken cache can do it; that theirs is broken is not known. The System tab has **Game cache** with its size and
Clear, which deletes the two files (nothing else in the folder) and leaves them when the game has them open.

## The Asian disc

The launcher said that seven of the disc's archives were not the game's own. They are: this pressing has the sound of the
films with speech (`/SOUNDS/STREAMS/CINEMATICS/<film>.XVAG`) in the archive of the film, the EU disc and the Asian disc of
#84 in `ENGLISH.PSARC`. The name of the extra file in `MULTIPLAYER.PSARC` fits its MD5 in the report, and for all seven
the entries and blocks of those files are what the table is longer by, to the byte. `port/archive_tables.inc` has both.
