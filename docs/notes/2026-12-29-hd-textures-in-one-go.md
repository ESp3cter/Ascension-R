# HD textures in one go: modtools.py hd (2026-12-29)

The pieces for an upscaled pack were there ([2026-11-26](2026-11-26-hd-textures.md)): `extract`, `upscale`, DDS pictures
in the game. A player had to find an upscaler and a model, a Python with Pillow and NumPy, and give two commands. `hd`
does it all with one, and in the form the launcher can start, watch and stop (a page for it comes later).

## The model

UltraSharp was the best of those tried in November, but its licence is CC BY-NC-SA; `realesrgan-x4plus` is BSD-3-Clause
and left a painted look: it takes the grain of stone and the weave of cloth for noise. `keep_detail` puts back what the
texture holds: the result brought down to the texture's size, what is missing there against the texture, brought up and
added, twice. What the model adds between the texels stays.

Fifteen textures (Kratos's clothes, blade and picked-up weapons, walls, floors, ornaments of the first level) halved,
compressed as BC1 again, made twice as big and compared with themselves. "Finest" is the strength of the finest octave
against the original's:

| | PSNR | finest |
|---|---|---|
| Lanczos | 29.8 | 0.36 |
| x4plus | 28.5 | 0.66 |
| x4plus and `keep_detail` | 29.4 | 0.74 |
| UltraSharp | 28.9 | 0.76 |

By eye the same: leather and cloth are back, and it cannot be told from UltraSharp. Grain made up on top (the texture's
own fine detail at twice the density) was worse in both and is not in.

In the game at 2560x1440 internal, the photo camera at the same place round Kratos with and without the pack: the wraps
on his arms, the greaves and the belt are clearly sharper, the blades and the skirt a little; of the level, the ground
near the camera is, far things are not.

## What it does

1. `Tools`: Pillow and NumPy wheels for the Kit's Python (3.14) from PyPI, Real-ESRGAN's Windows zip from its GitHub
   release, each at one version with its size and SHA-256 in the script, only with `--get-tools`. Unpacked into
   `hd-tools`; a Python that has the libraries uses its own. When Python lacks a root certificate Windows has not
   fetched yet, Windows' curl downloads the file instead; the checks are the same.
2. The scope's files read by several processes (`texture_sources`, `source_textures`, from the old `game_textures`): the
   whole game in 94 s, where `extract` took 7.5 minutes. Up to 512 or 1024 a side: the textures of 2048 and up are 36%
   of the texels and sharp already.
3. Sorted as `upscale` does, then batches of about 12 million texels through the upscaler, while the pool finishes the
   batch before and the normal maps (Lanczos, as before).
4. A picture is written whole or not at all and `hd-work/read` says which game it was read from, so a run that was
   stopped, or killed, goes on where it was.

| scope | textures | million texels for the upscaler | normal maps | the pack |
|---|---|---|---|---|
| hero | 497 | 81 | 26 | 380 MB |
| quick | 4,288 | 469 | 134 | 1,970 MB |
| full | 5,672 | 1,400 | 509 | 6,320 MB |

(the EU disc with its updates.) `--check` times ten small pictures on the card and works the time out from these.

## Checked

- With the Kit's Python in a folder named with an accent and brackets: the tools fetched, `hero` killed after 75 s with
  111 pictures made (none of them half written, no process left) and gone on with: 497 pictures, 10 minutes in all on an
  RX 6700 XT (i5-12400F). `--check` had said 8, hence its `OVERHEAD`. `quick` and `full` were read and sorted, not made.
- The 297 pictures also made by the first trial's scripts differ from them by 0.28 of 255 in the median.
- Every texture's biggest copy up to 1024 a side is among those read: 6,109 names, 5,704 different pictures.
- The game takes the pack from that folder, and the photo camera's pictures are as the first trial's.
- `tests/test_hdtextures.py`: a made-up game and a stand-in for the upscaler.

## Not tried

NVIDIA and Intel cards, a card with little memory, the US and Asian discs, Proton. The frame rate with this pack was not
measured; November's bigger one cost none here.
