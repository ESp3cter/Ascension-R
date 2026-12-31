/*
 * Ascension-R -- parts of the HUD left out (display.hud_health, hud_rage and hud_combo, all shown by default; issue #133)
 *
 * The title's HUD is made of its game objects (goGameObject, vtable 0x006A4020), from R_UI_SP.WAD, each with a name:
 *   gohealthbarmaster  the health and magic bars, the weapon and its element; under it gogeneralhudgeo, the blade they
 *                      lie on, with the red orbs: the count is its text, the orb two squares of its mesh and particles
 *   gorm_*             the rage meter: its frame, gems, glow and flames, and the buttons it shows
 *   gohitmetervis      the counter of the hits
 * func_00234438 shows or hides an object and all under it: models, particles, lights and texts. The title calls it for
 * every change, so a part left out is told "hidden" there. The title's own flag at +0x110 stays as the title wants it,
 * and what goes by it: the meters work, and a part that is put back shows as it would have.
 *
 * Three places of the title (scripts/ppu_hooks.json):
 *   0x00234438  func_00234438 on entry
 *   0x0002D928  func_0002D928, the texts of one object shown or hidden, on entry
 *   0x0030FAA8  the play camera, once a frame in play (gowa_camera_shake): a changed setting takes effect there
 */
#include "ppu_recomp.h"
#include "ps3emu/ps3_settings.h"
#include "camera.h"
#include "game_menu.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

extern "C" void ps3_indirect_call_to(ppu_context* ctx, uint32_t target);

static const uint32_t SHOW = 0x00234438;
static const uint32_t SHOW_KIND = 0x00202C24;     /* one kind of an object's parts: r4 1 on, 2 off; r5 the kind */
static const uint32_t PARTICLES = 15;
static const uint32_t TEXTS = 0x0002D928;
static const uint32_t SHAKE_HOOK = 0x0030FAA8;
static const uint32_t OBJECT = 0x006A4020;        /* goGameObject's vtable */
static const uint32_t PARENT = 0x20, DEFINITION = 0x24, FLAGS = 0x110;
static const uint32_t NAME = 0x14;                /* in the definition */
static const uint32_t HIDDEN = 0x00800000;

enum { P_NONE = -1, P_HEALTH, P_RAGE, P_COMBO, P_N };

static volatile int s_off[P_N];
static volatile int s_no_orbs;
static volatile int s_changed;

/* The objects the parts begin at, as the title showed or hid them. They go with their level's data: looked at again
 * before they are used. */
static uint32_t s_tops[32];
static int s_ntops;

/* Objects and what they are made of live on the title's heap, all of it committed. While a level loads an object may not
 * have all its parts yet, and what stands in their place leads anywhere. */
static int there(uint32_t a) { return a >= 0x70000000u && a < 0x7FFFF000u && !(a & 3); }

static void name_of(uint32_t object, char name[32])
{
    const uint32_t def = vm_read32(object + DEFINITION);
    int i = 0;
    if (there(def))
        while (i < 31 && (name[i] = (char)vm_read8(def + NAME + i)) != 0) i++;
    name[i] = 0;
}

static int part_of_name(const char* n)
{
    if (n[0] != 'g' || n[1] != 'o') return P_NONE;
    if (!strcmp(n, "gohealthbarmaster")) return P_HEALTH;
    if (!strcmp(n, "gohitmetervis")) return P_COMBO;
    return !strncmp(n, "gorm_", 5) ? P_RAGE : P_NONE;
}

/* The part an object is in, by its own name or by that of one it hangs under. */
static int part_of(uint32_t object)
{
    char n[32];
    for (int deep = 0; there(object) && deep < 16; deep++, object = vm_read32(object + PARENT)) {
        name_of(object, n);
        const int p = part_of_name(n);
        if (p != P_NONE) return p;
    }
    return P_NONE;
}

/* As the title has it: nothing from the object up says hidden. */
static int title_shows(uint32_t object)
{
    for (int deep = 0; there(object) && deep < 16; deep++, object = vm_read32(object + PARENT))
        if (vm_read32(object + FLAGS) & HIDDEN) return 0;
    return 1;
}

/* r3 the object, r4 0 to hide it. */
extern "C" void gowa_hud_show(ppu_context* ctx, uint32_t)
{
    const uint32_t object = (uint32_t)ctx->gpr[3];
    if (!there(object)) return;
    const int p = part_of(object);
    if (p == P_NONE) return;
    char n[32];
    name_of(object, n);
    if (part_of_name(n) != P_NONE) {
        int i = 0;
        while (i < s_ntops && s_tops[i] != object) i++;
        if (i == s_ntops) {
            if (s_ntops == (int)(sizeof s_tops / sizeof s_tops[0])) {   /* those of levels gone: the oldest goes */
                memmove(s_tops, s_tops + 1, sizeof s_tops - sizeof s_tops[0]);
                s_ntops--;
            }
            s_tops[s_ntops++] = object;
        }
    }
    if (s_off[p]) ctx->gpr[4] = 0;
}

/* The red orb beside the count is two squares of the blade's mesh, one on the other: its segments 3 and 4, four vertices
 * of 9 bytes each, the place in the first six. Without the orbs a square's corners are all at its first one, so nothing
 * of it is drawn. */
static void orb_icon(uint32_t object, int shown)
{
    static const uint32_t path[] = { 0xFC, 0x0C, 0x18, 0x18 };
    static const uint32_t segment[2] = { 0xC30, 0xE30 };
    const uint32_t VERTEX = 9;
    static uint16_t corner[2][4][3];
    static int kept[2];
    uint32_t mesh = object;
    for (uint32_t step : path) {
        mesh = vm_read32(mesh + step);
        if (!there(mesh)) return;
    }
    if (vm_read32(mesh) != 0x0001000D || vm_read32(mesh + 4) != 0xF10) return;
    for (int s = 0; s < 2; s++) {
        const uint32_t at = mesh + segment[s], v = at + 0x80;
        if (vm_read32(at) != 0x8323FF00 || vm_read32(at + 8) != 0x00040006 || vm_read32(at + 0x20) != (v | 1)) return;
        uint16_t now[4][3];
        for (int i = 0; i < 12; i++) now[i / 3][i % 3] = vm_read16(v + VERTEX * (i / 3) + 2 * (i % 3));
        const int whole = memcmp(now[0], now[1], sizeof now[0]) != 0;
        if (whole) {
            memcpy(corner[s], now, sizeof now);
            kept[s] = 1;
        }
        if (whole == shown || !kept[s]) continue;
        for (int i = 3; i < 12; i++) vm_write16(v + VERTEX * (i / 3) + 2 * (i % 3), corner[s][shown ? i / 3 : 0][i % 3]);
    }
}

/* r3 the object, r4 0 to hide its texts. func_00234438 comes here last, its other parts done: the orb's glitter, the
 * particles of the same object, goes too. */
extern "C" void gowa_hud_text(ppu_context* ctx, uint32_t)
{
    const uint32_t object = (uint32_t)ctx->gpr[3];
    if (!there(object)) return;
    char n[32];
    name_of(object, n);
    if (strcmp(n, "gogeneralhudgeo")) return;
    orb_icon(object, !s_no_orbs);
    if (!s_no_orbs) return;
    const ppu_context was = *ctx;
    ctx->gpr[4] = 2;   /* off */
    ctx->gpr[5] = PARTICLES;
    ctx->gpr[6] = 0;
    ctx->lr = TEXTS;
    ps3_indirect_call_to(ctx, SHOW_KIND);
    *ctx = was;
    ctx->gpr[4] = 0;
}

extern "C" void gowa_hud_frame(ppu_context* ctx)
{
    if (!s_changed) return;
    s_changed = 0;
    const ppu_context was = *ctx;
    int kept = 0;
    for (int i = 0; i < s_ntops; i++) {
        const uint32_t object = s_tops[i];
        char n[32];
        if (vm_read32(object) != OBJECT) continue;
        name_of(object, n);
        if (part_of_name(n) == P_NONE) continue;
        s_tops[kept++] = object;
    }
    s_ntops = kept;
    for (int i = 0; i < kept; i++) {
        *ctx = was;
        ctx->gpr[3] = s_tops[i];
        ctx->gpr[4] = title_shows(s_tops[i]);
        ctx->lr = SHAKE_HOOK;
        ps3_indirect_call_to(ctx, SHOW);
    }
    *ctx = was;
}

static void read_settings(void)
{
    const char* health = ps3_settings_str("display", "hud_health", NULL, "on");
    s_off[P_HEALTH] = ps3_settings_ieq(health, "off");
    s_no_orbs = s_off[P_HEALTH] || ps3_settings_ieq(health, "no_orbs");
    s_off[P_RAGE] = !ps3_settings_bool("display", "hud_rage", NULL, 1);
    s_off[P_COMBO] = !ps3_settings_bool("display", "hud_combo", NULL, 1);
}

extern "C" void gowa_hud_changed(void)
{
    read_settings();
    s_changed = 1;
}

extern "C" void gowa_hud_start(void)
{
    read_settings();
    if (s_no_orbs || s_off[P_RAGE] || s_off[P_COMBO])
        fprintf(stderr, "[gowa] HUD left out:%s%s%s\n",
                s_off[P_HEALTH] ? " health, magic and orbs;" : s_no_orbs ? " red orbs;" : "",
                s_off[P_RAGE] ? " rage meter;" : "", s_off[P_COMBO] ? " hit counter;" : "");
}
