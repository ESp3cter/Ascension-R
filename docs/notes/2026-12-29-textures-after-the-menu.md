# Coarse textures in and after the items menu (2026-12-29)

Issue #120: the pictures of the items menu are coarse for some seconds as it opens, and after it closes the world is
drawn in low textures for 5 to 8 s. Seen here on 0.7.2 too, at 60 frames a second.

## What the title does

- The streaming pass (func_003A0780) runs once a frame. A texture whose stamp (the frame it was last drawn in) is the
  limit at 0x83CD44 behind the frame counter at 0x9B9988, 240 frames, is old: the pass trims the oldest, one a frame.
- The items menu covers the screen and the title draws nothing of the world behind it. 4 s into the menu every texture
  of the world is old: the streamed textures went from 114 MB to 69-82 MB in about 3 s.
- They come back at 14-26 MB a second once the world is drawn again, hence the seconds of low textures.
- The opposite as it opens: play keeps the textures at their budget (114.2 MB there), and with none of it free the
  menu's textures got no bigger levels until the world's had become old.
- The limit is taken from the counter without a sign. A limit past the counter makes every texture old, not none.
  Unlock FPS scales the limit by the frame rate (2026-11-24-unlock-fps-pool.md), and had it at 3840 in the first
  seconds of a session, before the counter was there.

## What was tried

| In the menu | The menu's pictures | The world after it |
| --- | --- | --- |
| as the title does it | sharp once the world's textures are old | coarse for 5-8 s |
| the limit longer by the menu's frames | coarse for as long as it is open: no allocation at all in 24 s | sharp at 0.9 s |
| the same, with 8 MB of the budget kept free | sharp | sharp at 0.9 s |

The second one looked right as long as only the first page of the menu was opened with room to spare: it takes a full
budget (some 18 s of play) and another page to see it.

## What it does now

`port/vram_guard.cpp`, `old_age_frame`: 0x0097602C is 1 in the title's pause and items menus, 0x008DD03C in the pause
menu and its pages alone. In the items menu:

- with less than 8 MB of the budget free, the limit is a 24th of the one in play (10 frames at 60), so the pass takes
  the textures not drawn for longest until there is room;
- else the limit is longer by the menu's frames, until the menu has been closed for as long as the limit in play.

A level's load has the limit of play at once, for its data needs the room (#39, #42). The pause menu has it too: the
world is drawn behind that one, so the room made would go to the world on the screen, and what is off it be lost. The
limit never passes the frame counter.
