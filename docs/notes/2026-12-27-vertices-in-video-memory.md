# The vertexes and constants in video memory: tried, not kept (2026-12-27)

The kept vertexes and their indexes (`rsx_kept.h`, `VTX_RESIDENT_MB`), the frame's own and the draws' constants are in
upload heaps: system memory the GPU reads over PCIe. [2026-11-14](2026-11-14-resident-restarts.md) left open what that
costs. RPCS3 has an option for it ("Use Re-BAR for GPU uploads").

## The test

A temporary switch made `vp_vb` and `vp_ib`, and apart from them `vp_cb` and `vp_fpcb`, in a `D3D12_HEAP_TYPE_GPU_UPLOAD`
heap (video memory the CPU writes directly). i5-12400F, RX 6700 XT, the parasites' fight replay, Unlocked, VSync off,
1280x720, `graphics.gpu_overlap` off.

- **What is read:** about 32 MB a batch: kept vertexes 16, their indexes 7, the frame's own vertexes 6.5 and indexes 2.5.
- **By turns within one run,** 4 s each after 1 s left out, 24 turns in the fight, fitted with a smooth curve in time:

  | moved to video memory | GPU time, ms a frame | frame time, ms |
  |---|---|---|
  | vertexes and indexes | -0.09 ± 0.15 | +0.53 ± 0.37 |
  | constants | -0.27 ± 0.15 | -0.41 ± 0.37 |

  Of a GPU time of ~6.3 ms. Many of the turns ran at the title's 60, so the frame time says less than the GPU's.
- **Whole runs,** as the order was: upload 50.8 fps, vertexes moved 48.3, all moved 48.6, all moved 51.4, upload 51.0.
- The pictures looked the same.

Nothing to gain on this PC, and 570-780 MB more video memory: not kept.

## Not measured

A narrower link. 32 MB take a little over 1 ms on this card's PCIe 4.0 x16, beside the GPU's other work. On a card with
four lanes, or an old board, the same bytes would take several times as long. The next thing to try there is a copy of the kept
blocks in a default heap, which needs no Re-BAR.
