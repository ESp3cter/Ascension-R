# Five seconds of standing still: a lock that spun (2026-12-27)

Issue #83, a report of 0.6.2 from an i7-4790 (4 cores, 8 threads) with **Leave out hidden objects** on: the sound is
right, but the whole game stood still twice in 23 minutes, for 5.03 and 4.92 s. The two freezes hold 432 of the session's
448 silent blocks, 82 of the first one's 96 gaps because the game had not asked for the audio's work at all. Their 0.6.0
report, with the option off, has none.

## Cause

`[spurs-long]` caught an SPU worker in an EDGE job both times, 32 of 32 samples of its host code at `0x151E92`/`0x151E9C`.
The map of the release puts that in `cellGcm_zpass_hidden`, in the wait for `s_zp_lock` (`cellGcmSys.c`): a spin that never
gave its processor away. Nothing waits while holding that lock, only some reads and writes of memory. So its holder had
been preempted, and did not get a processor back:

- the lock is shared by the SPU workers (normal priority), the RSX walker and the render thread (highest);
- the audio's work had a core to itself (`SPURS_LANE_CORE`), which leaves the rest of the process 6 threads;
- a waiter of a higher priority that spins keeps the holder off its processor. Windows helps a thread only after it has
  starved for about 4 s, which fits the length of the freezes.

The log does not name the holder, so the last step is a conclusion, not a measurement. The lock is as old as the late
counts, but only `skip_hidden` takes it for every mesh in every SPU worker.

## Measured

The fight's replay with `skip_hidden` on, from 78 s on with fewer logical processors, one of the cores for the audio; both
locks in one executable, one run each. The longest wait for the lock:

| | spin | `SRWLOCK` |
|---|---|---|
| 8 logical processors | 3.6 ms | 11 ms |
| 4 logical processors | **501 ms**, five more of 326-338 ms | **13 ms** |

The first row shows no freeze: this CPU (i5-12400F) is too fast for it. A small program with only the pattern (one normal
thread preempted with the lock by two of the highest priority, 2 logical processors): 112-241 ms with the spin, 0 ms with
`SRWLOCK`, 3 runs each. The full 5 s were not reproduced here.

## Change

In the fork: `s_zp_lock` and `s_flip_lock` (the same kind, with the walker and the title's threads) are `SRWLOCK`s, whose
waiters sleep. The PPU's reservation locks (`resv_lock`, `ppu_loader.cpp`) are taken far too often for that; they still spin,
and sleep 1 ms after 4096 turns.

With the change as it is now, 4 logical processors: no SPU run of 0.5 s or more. On all 12 threads, unlocked at 120, the
fight's first 40 s, 3 runs each: 46.1, 48.3 and 42.0 flips/s against 47.4, 46.1 and 39.3 before, no difference beyond the
runs' own.

Left as they are: the spinning locks that only threads of one priority wait for (`spu_edge_memo.c`, `edge_prop.c`), those taken
once (`s_vr_lock`, `g_lwm_tab_lock`), and an SPU channel's (`SPU_CH_LOCK`), which has two sides only.
