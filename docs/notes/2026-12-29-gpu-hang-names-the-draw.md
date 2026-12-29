# A GPU hang that names its draw (2026-12-29)

Issue #121: on a GTX 1070 (driver 582.78) the picture stops in fights and the log has `device lost ... 0x887A0006`
(`DXGI_ERROR_DEVICE_HUNG`), since 0.2.0. The reporter ruled out most settings, and ran with `D3D12_DRED=1`: the frame's
list stopped at 908 of 1,135 operations with only indexed draws around it, and no page fault. So a draw did not end in
the 2 s Windows gives it. DRED does not say which draw that is. The hang of 2026-11-07 stopped at a barrier and is
another one. This one has not been seen here, and its cause is not known.

## Draw marks

`D3D12_DRAW_MARKS=1` (or `D3D12_DRED=1`): the GPU writes the number of each guest draw as it gets to it, and again once
it and all before it are done, into memory of the process's own, which outlives the device. When the device is lost the
log says which draws were begun and not finished, with the programs, the index count, the target and the viewport:

    [draw-marks] recorded up to draw 1694062; the GPU began 1692817 and finished 1692816
    [draw-marks] draw 1692817, op 1065 of frame 3300: vertex program 0xB3A3FB0D, pixel program at 0x01AEF382, ...

Off otherwise: it is two writes a draw. The game turns it on by itself when one of the last five sessions lost the
device, so that the log of the next time has it without the player doing anything.

`D3D12_LOSE_DEVICE=<frame>` gives the device up (`RemoveDevice`, this process's alone) with that frame's work on the
GPU, to test this.

## The lights' loops

All 69 vertex programs of the archives with branches light a vertex in five loops, over ranges of one table of 50
lights (c315, c365, c415). The ends are constants, c465 to c467: some 100 rounds and the blocks between them at most.
The text for them went up to 16,384 rounds, a guard against a program that never ends. With constants that are not the
program's, that is 150 times the work for each vertex, which a card may not get through in 2 s. The guard is 256 for
this title now (`rsx_vp_set_loop_rounds`). The programs are drawn in the first boss fight, with 2 lights there.

Whether that is the hang of #121 is not known: nothing seen says that the constants were wrong. The marks print them.
The new text of those programs is compiled at the first start, with the rest that a new version builds.
