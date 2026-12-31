# Textures striped by the packing of 0.7.5 (2026-12-31)

Issue #131 (0.7.5): bands of another picture in textures, on any object, at random. The band in the report's picture is
found whole in the game: the 256x256 level of another level's texture, read as rows of guest memory. So data of one
texture lay in the block of another. #129 looks the same.

It is the packing added in 0.7.5 (docs/notes/2026-12-30-pool-holes.md). "The pictures are whole" there came from
screenshots, which was not enough. The check used now: every DXT texture the port binds is dumped with an id of its data
(`GOWA_DUMP_TEXTURES=1`), and an id in no level of any texture of the bench's levels is wrong data.

## The cause

A move of a block is a copy by the RSX. The manager queues it in its pass and sends it at the end of the frame, after
label 0x4E. Its table says at once that the block is at its new place, and the old one is the pool's room again.

In the same pass a texture may grow (func_0039F7C8): it takes a larger block from the room, and the disc's data is read
straight into it by the CPU. After a run moved up, that room is what the run has left, and its copy is yet to be made.
The console's RSX copied it before the disc came. Here a copy waits for the draws before it that read textures
(docs/notes/2026-11-15-copies-before-texture-reads.md), about 40 ms in the log, and the disc is faster. The copy then
takes the new texture's data along, and the moved texture has a band of it until it is loaded again.

The game's own packer has the same gap. It was not seen to happen with it: it packs seldom, one run a frame, and mostly
with much room. Since 0.7.5 there are many runs one after another just as the room is short.

## What changed (port/vram_guard.cpp)

- The sources of the moves queued, and of those sent in the last pass, are kept. A pass begins only when the label of
  the one before is there, so two passes later a move is done.
- `gowa_vram_pack` (0x003A0A04): while such a source lies in the room, no texture grows in the pass. r29 is made 0, the
  game's own switch, used in a pass that finishes a grown texture. It also keeps textures from being trimmed for the one
  that would grow. Holding back the growth alone (at 0x003A1114) was tried: the trims went on, and cut a block whose
  data was still to be copied.
- `gowa_vram_loader` (0x0039DAB8): the loader writes with the CPU too, and is told to come back in the same case.
- Both give up after 2 s, so that packing without end holds nothing back for good.

Tried and left: giving out a place below such a source, by lowering the pool's top. More textures were wrong (60).

The load line in the log says how often either was held.

## Measured

New game to HECABAS and 14 more levels, 125 s. Two ids are not the game's in every run, also with the packing off.

| | DXT textures | Not the game's |
|---|---|---|
| 0.7.5, `GOWA_VRAM_PACK=0` | 678 | 2 |
| 0.7.5, as shipped | 756 | 2 |
| 0.7.5, packed from the start (`GOWA_VRAM_PACK_ROOM=190`) | 807 | 31 |
| Now, packed from the start, two runs | 786, 773 | 2, 2 |
| Now, as shipped | 786 | 2 |

The state of #123 again (the test build of the 0.7.5 note, on the Cyrene save): CYN900 comes in with 0.1 MB of room and
107.5 MB of holes. One request, 12 frames, 101 MB of room after it; the loader was held 4 times and the growth in 2
frames; the level loads and play goes on. The bench's list of ids has no Cyrene textures, so those were looked at: whole.

Not measured: frames a second. As shipped, the growth was held in 7 frames of the run.
