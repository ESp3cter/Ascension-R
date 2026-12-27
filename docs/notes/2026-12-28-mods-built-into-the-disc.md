# A mod built into the disc's archives, and the 1.12 update (2026-12-28)

Issue #113 was a rebuilt `RESOURCES.PSARC` ([note](2026-12-27-changed-archives.md)): an Arabic translation made for the
disc's own version, 1.00. It works where the game runs without its update, and stopped at a black screen here.

## Why

The updates bring no whole WAD of the disc's archives, but `.PATCH` files: steps that copy ranges of the disc's file by
their places, and one with the update's own data. `R_PERM.WAD.PATCH` of `TPPS5.PSARC` is

| step | from | bytes |
|---|---|---|
| 1 | the disc's file, 0 | 13,033,472 |
| 2 | its own data: the entry `ANM_camera` | 600,208 |
| 3 | the disc's file, 0xD0A8C0 to its end | 216,768 |

Over a file of another size step 3 takes the wrong bytes, and the WAD is broken. Shown with the EU disc:

| `RESOURCES.PSARC` | the game |
|---|---|
| `R_PERM.WAD` 41 KB shorter (a whole, valid one) | stops after `WAD_R_PERM.DCB`, as in the report |
| rebuilt the same way, every file the game's own | starts |

## What the pack does now

`modpack.py` (`fit_changed`) looks at the files of the disc's archives that an update patches, and puts a changed one
into the pack as a `.PATCH` of one step, so that it is used whole:

- **Which are changed.** The newest `.PATCH`'s ranges end where the file does, in 124 of the 145 on the EU disc; the
  sizes of the other 21 are in the script. A file of another size is changed.
- **A WAD** gets the update's entries in place of its own of that name, when the `.PATCH` brings whole entries and each
  is in the WAD once. That is so for `R_PERM.WAD`. Where it is not so, the file is used without the update's part.
- **A language file** (`R_LANG_<lang>.WAD`) keeps its letters and its texts. Texts the update added are the update's, and
  so are lines whose `[..]` tokens it changed (buttons). A subtitle with another time keeps the mod's words.

It is made with mods off as well, and for an archive a mod brings in its `files\`. The game's start looks at the sizes in
14 archives' tables of contents (`port/archive_sizes.inc`) and runs the packer only when they are not the game's own.

## The Arabic mod itself

Its package has two forms, and the reporter named it later the same day. Looked at through their tables of contents and
the language file alone:

- **For 1.00**, a `RESOURCES.PSARC`: not `R_PERM.WAD` but `R_LANG_EN.WAD` is another, 4,957,792 bytes for 819,264. The
  Arabic letters are in its fonts at Cyrillic characters, joined and in the order they are drawn; the Latin ones stay.
- **For 1.12**, a `TPPS5.PSARC`: its `R_LANG_EN.WAD.PATCH` has the whole file in its own data and takes nothing from the
  disc's. It needs no change here: as a mod's `files\TPPS5.PSARC` it stands for the update's. The pack leaves it alone.

Both language files were played on the EU disc in place of its English: the first level's tutorial texts are Arabic. Of
the first, 4,352 of 4,968 entries keep the mod's words. Subtitles it adds for sounds that have none are left out.

The US disc's language files are not all of the EU disc's sizes; the ranges of its `TPPS5.PSARC` end where they do, for all
19 files of `RESOURCES.PSARC` it patches.

## Tested

The EU disc with a mod whose `RESOURCES.PSARC` has an `R_PERM.WAD` 4 KB longer and every English line changed: the title's
menu shows the changed lines, and a replay of the first level goes as it does with the game's own archive. An archive
changed in the disc's own folder, with mods on and off, on made-up files (`tests/test_mods.py`, `tests/test_modpack.py`).

Not tested: the US disc and the mod's whole archives in the game. A mod that has changed a file and kept its
size is not found, and the update goes over it as before. Text that the update brings comes in the game's own
language: with a mod whose letters stand in place of the Latin ones it will not be readable.
