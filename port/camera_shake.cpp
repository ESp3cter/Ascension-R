/*
 * Ascension-R -- how much the camera shakes in play (graphics.camera_shake, 100 per cent by default; issue #124)
 *
 * The title has two of these effects, objects of its class goCameraSway: "CameraSway" (0x83A35C), a slow drift as of a
 * camera held by hand, and "CameraShake" (0x83A360), what hits, blasts and heavy steps start. Each has a list of what
 * moves the camera now and makes one 4x4 matrix of it a frame, at +0x70, the identity when nothing does.
 *
 * Two places of the title (scripts/ppu_hooks.json):
 *   0x0030FAA8  func_0030B084, the play camera, has both matrices made and is about to multiply them into its place: the
 *               shake's is taken part of the way from the identity.
 *   0x003B7790  func_003B7718, an animation's event starts such an effect, or the pad's rumble, which is another kind:
 *               with "scenery" the shakes of Kratos and of who he fights start with no weight.
 * In play only: the in-engine cinematics keep theirs, as with the field of view.
 */
#include "ppu_recomp.h"
#include "ps3emu/ps3_settings.h"
#include "camera.h"
#include "game_menu.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern "C" void gowa_hud_frame(ppu_context* ctx);   /* hud.cpp */

static const uint32_t SHAKE = 0x0083A360;
static const uint32_t MATRIX = 0x70;
static const uint32_t KIND_SHAKE = 12;   /* of an effect, at its +4; the rumble is 13 */

static volatile float s_amount = 1.0f;
static volatile int s_scenery;           /* full, but none of the fights' */

static float read_f(uint32_t a) { const uint32_t u = vm_read32(a); float f; memcpy(&f, &u, 4); return f; }
static void write_f(uint32_t a, float f) { uint32_t u; memcpy(&u, &f, 4); vm_write32(a, u); }

extern "C" void gowa_camera_shake(ppu_context* ctx, uint32_t)
{
    gowa_hud_frame(ctx);
    const float k = s_amount;
    if (k >= 1.0f || !gowa_in_play()) return;
    const uint32_t shake = vm_read32(SHAKE);
    if (!shake) return;
    /* The turns are a few degrees at most: a straight line between the two matrices is as good as a turn. */
    for (int i = 0; i < 16; i++) {
        const uint32_t at = shake + MATRIX + 4 * i;
        const float still = i % 5 ? 0.0f : 1.0f;
        write_f(at, still + (read_f(at) - still) * k);
    }
}

/* r4 the effect, f1 its weight; r30 is still the caller's (func_00148264), +0x10 the creature whose animation it is. */
extern "C" void gowa_shake_from(ppu_context* ctx, uint32_t)
{
    if (!s_scenery || vm_read32((uint32_t)ctx->gpr[4] + 4) != KIND_SHAKE || !gowa_in_play()) return;
    if (gowa_fighter(vm_read32((uint32_t)ctx->gpr[30] + 0x10))) ctx->fpr[1] = 0.0;
}

extern "C" void gowa_shake_changed(void)
{
    const char* s = ps3_settings_str("graphics", "camera_shake", NULL, "100");
    const double v = atof(s);
    s_scenery = ps3_settings_ieq(s, "scenery");
    s_amount = !s_scenery && v >= 0.0 && v <= 100.0 ? (float)(v / 100.0) : 1.0f;
}

extern "C" void gowa_shake_start(void)
{
    gowa_shake_changed();
    if (s_scenery) fprintf(stderr, "[gowa] camera shake in play: not from fights\n");
    else if (s_amount < 1.0f) fprintf(stderr, "[gowa] camera shake in play: %.0f%%\n", s_amount * 100.0f);
}
