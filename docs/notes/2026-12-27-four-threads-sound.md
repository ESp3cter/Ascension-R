# Sound on a CPU with four threads: fewer SPU workers, a higher priority (2026-12-27)

Issue #114: 0.6.2 on an i5-2400 (four cores, one thread each, no AVX2). The first real CPU without AVX2: the Kit's build
for AVX works, half its 10 s windows under 17.5 fps, and 5,130 blocks of silence in 30 minutes. The audio's SPU work ran
67% of the time and had the processor for 54%. A core of its own ([2026-12-24](2026-12-24-audio-own-core.md)) needs
cores with two threads.

## Tried on an imitation

The process kept to four cores, one thread of each (CPU sets, i5-12400F), the parasites' fight replay with the report's
patches, workload 7 slowed. The setups changed by turns of 3 s within a run (0.7 s left out after each change):

- **six workers:** SPU 5's own worker takes nothing, the audio has the only one there (`SPURS_RESERVE=7:5` does this);
- **time critical:** the audio's worker at `THREAD_PRIORITY_TIME_CRITICAL`.

Blocks of silence a second, blocks waited for a second:

| runs | as it is | six workers | time critical |
|---|---|---|---|
| workload 7 +200%, 1 run | 1.3, 6.0 | 4.5, 24 | 0, 0 |
| +300%, 1 run | 0.8, 14 | 9.9, 21 | 4.5, 18 |
| +220% by CPU time, 2 runs | 0.2, 3.0 | | 0.3, 1.0 |
| the same, all other SPU work +120%, 2 runs | 0.7, 6.7 | 0.2, 4.9 | 0.4, 7.3 |

- Each number comes from a few turns out of 5 to 32, and the order changes from run to run: nothing shown either way.
- The frame rate was the same within the spread, six workers included.
- The last imitation runs at the report's frame rate (19), but loses a quarter of the blocks the report does.
- `SPURS_WID_SLOW` spins by the clock, so time other threads take is made longer as well. The last two rows used a
  version that counts the thread's own cycles.

Not changed. Both can be tried on the real CPU without a new build: `SPURS_RESERVE=7:5`, and `SPURS_BOOST_MMCSS=1` for
the priority.
