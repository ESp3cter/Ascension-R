# The VRAM pool short with tens of MB of holes (2026-12-30)

Issue #123 (0.7.3, US disc, Ryzen 7 9800X3D, RX 9070 XT, 60 fps): the game stops each time at a door in Cyrene, as
CYN450 loads behind it. The log:

    the pool is short: 0x15560 bytes asked for, its top at 0x13C00; 872 live blocks of 962 in the table, 126.5 MB,
    ... with 65.6 MB of holes between them; 0 moves queued; the manager's pass in 600 of its last 600 frames

The texture gets no block, the game writes its fields to address 0, and the main thread never comes back. The same kind
as #39 and #42 (docs/notes/2026-11-24-unlock-fps-pool.md), with the 16 MB reserve in place.

## Why the holes stay

1. **The packer passes small holes over.** func_0039F3C4 looks for the first hole. One of 1 MB and up has the run of
   blocks below it moved up into it. A smaller one has up to eight of those blocks moved down into the pool's room, so
   that the hole grows; if the first does not fit in the room it goes on to the next hole. Past the last it clears the
   flag [0x9B26A4], "the pool has holes". With no room left and every hole under 1 MB it does nothing and says there are
   none. The report's pool: 962 entries less 872 blocks are 90 holes, 0.73 MB each on average. A model of the two
   functions on pools of that shape stuck 4 times in 5, with 38 to 45 MB of holes.
2. **It moves one run a frame.** In the bench's level the room fell to 0.0 MB with 35 to 70 MB of holes and stayed near
   it for seconds.
3. **The loader keeps it from running.** While it works ([0x9DDEA0] not 0) the manager does not call the packer unless
   the loader asks ([0x9E02E8] = 1), which it does only with the flag set, and nothing sets the flag meanwhile.

## What changed (port/vram_guard.cpp, ABI 23)

Under 32 MB of room (`GOWA_VRAM_PACK_ROOM`):

- `gowa_vram_hole` (0x0039F550): a hole of 64 KB and up is packed as a large one.
- `gowa_vram_pack` (0x003A0A04): the packer is called again in the same pass, within the game's own 16 MB a frame.
- `gowa_vram_loader` (0x0039DAB8): with 8 MB of holes the flag is set for the loader, which then asks and waits.

`GOWA_VRAM_PACK=0` is the game's own way. A load's line says how often the loader waited.

**A wait without end in the game's loader**, found with requests forced: an item that runs over the end of the loader's
ring buffer is put together in state 3, and one left there for the packing is not taken up again (func_003F7CA4 returns
at once when no bytes are to come). The load then never ends. It takes the flag set at such an item. In that state the
texture is now always made.

## Measured (RX 6700 XT, the bench's level, cap off, FSR)

| | The game's way (3 runs) | Packed (2 runs) |
|---|---|---|
| Least room, a sample a second | 0.0 MB in each | 11.2 and 19.7 MB |
| Seconds under 5 MB | 3, 5, 5 | 0, 0 |
| Frames a second, the first 36 s | 53.4, 54.7, 54.8 | 53.5, 55.2 |
| Longest frame in the level | 61-64 ms | 63-70 ms |

Tried harder, with every hole packed from the start (`GOWA_VRAM_PACK_ROOM=190`) and every seventh texture made to ask:
the bench's level and the Cyrene save, about 400 waits of the loader and 6,000 more runs in each. All levels loaded, and
the least room was 24 MB. The screenshots looked whole, but textures were not: 2026-12-31-pool-moves-under-writes.md.

The report's state, made on purpose: a test build whose packer passes every hole over while the loader is idle, on the
Cyrene save, so that CYN900 loads with 0.1 MB of room, 108 MB of holes and the flag not set:

- `GOWA_VRAM_PACK=0`: "the pool is short: 0xAAAB0 bytes", the writes to address 0 from func_0039B93C and func_005232B0 as
  in the report, and the game stops.
- As it is now: one request, 12 frames, 104 MB of room; the level loads and play goes on.

Not tried: CYN450 itself. The report's save is of the US disc, which the EU disc here does not load.
