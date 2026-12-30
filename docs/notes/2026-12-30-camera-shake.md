# Camera shake as a setting (#124)

`graphics.camera_shake`: 0 to 100 per cent of the game's own, 100 by default, or `scenery`, all but the fights'.

- func_00172B14 makes two objects of the class goCameraSway: "CameraSway" (kept at 0x83A35C) and "CameraShake"
  (0x83A360). Each has a list of what moves the camera now (+0x50). func_00172870 makes one 4x4 matrix of it a frame, at
  +0x70, the identity when the list is empty.
- func_0030B084, the play camera, has both made at 0x30FA94 and 0x30FAA0 and multiplies them into its place from
  0x30FAA8 on. The hook is there: it takes the shake's matrix part of the way from the identity (`port/camera_shake.cpp`).
- In play only (`gowa_in_play`), as with the field of view.

## Hits and the rest

In the camera's list all shakes look the same: five sizes, 0.2 to 0.75 s, that hits and the level share. Where one starts
it can be told whose it is. func_00148264 plays an animation's events, knows the creature whose animation it is
(r30 + 0x10) and calls func_003B7718 with the effect. An effect's +4 is its kind, 12 the camera's shake, 13 the pad's
rumble; the two come in pairs. The second hook is at 0x003B7790, where f1 is the effect's weight: with `scenery` a shake
of a creature that fights starts with none. The things a level moves are creatures too, with controllers of their own
(goPassiveAI, goNeoIO), as the damage cheat already knew.

Camera shakes started in two replays, the effect, its time and the creature logged:

| | Kratos | enemies | things of the level |
|---|---|---|---|
| the first level's fight with the parasites | 8 | 3 | 9 |
| the Grotto | 21 | 16 | 0 |

Shakes also start without an animation (func_003B77E8, func_003B7840, and the scripts' SCR_CameraShake); none did in
these two. With `scenery` they stay.

The sway in that fight was a slow drift of the camera, under one degree over a second or so: left as it is.

## Measured

The same replay, the setting switched between 0 and 100 every 1.5 s. The turn of the play camera from one frame to the
next, against the turn of the frame before it:

| in the 0.35 s after a shake starts | frames | median | mean | 95th percentile |
|---|---|---|---|---|
| 100 | 267 | 0.311 deg | 0.482 deg | 1.542 deg |
| 0 | 118 | 0.011 deg | 0.065 deg | 0.306 deg |

Between the shakes the median is 0.005-0.007 deg either way. What is left at 0 is the camera following Kratos.

With `scenery`, the shake's matrix read from outside while the same fight ran: the arena's shakes came (four stretches of
them in 5 s), and none in the seconds of the hits, where the full setting had eight.

Not tried: the later levels, the US and Asian discs, and the multiplayer.
