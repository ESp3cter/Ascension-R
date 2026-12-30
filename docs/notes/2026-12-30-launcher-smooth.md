# A smoother launcher

The launcher felt heavy: a tab scrolled at about 21 frames a second on a 120 Hz screen, 60 pixels at a jump.

## Where the time went

Measured inside the frame, on a 120 Hz screen with an RX 6700 XT:

- `ID2D1HwndRenderTarget::EndDraw` kept every frame for 30 ms (up to 47 ms), with next to no CPU used. The drawing
  before it took hundredths of a millisecond.
- The scene's timer asked for 33 ms. Windows' timers go in ticks of 15.6 ms, so it came every 47 ms: 21 frames a
  second instead of 30.
- A frame that scrolls laid out every text of the tab again, several times each.

## What changed (`port/launcher.cpp`)

- `rt_flip`: the window is shown through a Direct3D 11 swap chain that flips, one frame ahead at most, with Direct2D
  drawing on it. `ID2D1HwndRenderTarget` stays for Windows before 8.1 and on Wine, where the new way was not tried;
  `GOWA_LAUNCHER_OLD_TARGET=1` asks for it.
- `layout`: the text layouts are kept, by the text, its format, its box and the language. Rows out of sight are not drawn.
- Scrolling eases to where the wheel sent it, at the screen's pace, in whole pixels. A step follows Windows' own
  setting: 3 lines are 90 pixels.
- What changes fades in: 130 ms for a tab, a list, the keyboard keys and the toast, 90 to 110 ms for what is under the
  mouse and what is clicked. Not while a tab scrolls.
- With "Show animations in Windows" off, none of it moves, as before.

## Measured

| | before | after |
|---|---|---|
| time between frames, scrolling | 47 ms | 8.3 ms (the screen's 120 Hz) |
| 95 in 100 of them within | 48 ms | 8.4 ms |
| work in a frame that scrolls | - | 1.6 ms |
| scene | 21 fps | 31 fps |
| CPU at rest (cycles), of a core | 3.7% | 4.4% |
| working set at the start / after every tab | 57 / 58 MB | 64 / 70 MB |

The tabs' pictures are the same to the pixel in both styles and in Chinese, but for scrolled tabs, which moved by less
than a pixel: their place is now a whole one.

Not tried: NVIDIA and Intel cards, screens of 60 Hz and of 150% and more, Windows 10.
