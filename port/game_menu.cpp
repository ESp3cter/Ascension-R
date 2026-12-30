/*
 * Ascension-R -- the menu over the running game (system.game_menu, on by default)
 *
 * F1, or the pad's buttons of system.menu_buttons (menu_buttons.h), opens it: the settings of the launcher that can change while the game runs,
 * on four tabs. A change takes effect at once and is kept in the settings file, so the launcher shows it the next time.
 * What the renderer or the title takes only at its start (the internal resolution, frame generation, Unlock FPS, mods)
 * is not here, nor is a setting this session cannot change (rsx_d3d12_backend_live).
 *
 * In play the world stands still meanwhile (photo_camera.cpp, gowa_photo_step), but not with other players. The pad
 * comes through cellPad's filter, on the title's thread, and the keys from the window's, so the keyboard works while
 * a level loads too, when the title does not read the pad. The panel is drawn here with GDI, on a thread of its own,
 * and handed to the renderer as a picture; so is who is online, while the game looks for a match. Names, values and
 * descriptions are the launcher's (gowa_option).
 */
#include "../ps3recomp/libs/input/cellPad.h"
#include "../ps3recomp/libs/video/rsx_d3d12_backend.h"
#include "ps3emu/ps3_settings.h"
#include "camera.h"
#include "game_menu.h"
#include "menu_buttons.h"
#include "i18n.h"
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <string>
#include <vector>
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

extern "C" const wchar_t* rsx_ui_font_w(void);   /* rsx_dxc.h */

extern "C" int gowa_title_patch_on(const char* id);
extern "C" int gowa_online_mode(void);                       /* multiplayer.cpp: 3, Auto */
extern "C" void gowa_online_players(char* out, size_t n);

enum { B_UP = 0x10, B_RIGHT = 0x20, B_DOWN = 0x40, B_LEFT = 0x80, B_L1 = 0x0400, B_R1 = 0x0800,
       B_CIRCLE = 0x2000, B_CROSS = 0x4000 };
enum { A_NONE, A_UP, A_DOWN, A_LEFT, A_RIGHT, A_NEXT, A_BACK, A_TAB_LEFT, A_TAB_RIGHT, A_TOGGLE };
enum { M_CHEATS, M_GRAPHICS, M_DISPLAY, M_CONTROLS, M_N };

static const char* const k_tabs[M_N] = { "Cheats", "Graphics", "Display", "Controls" };

struct Item {
    int tab;
    const char *section, *key;
    int most;   /* the first so many values only: the rest need a start; 0 all */
};
static const Item k_items[] = {
    { M_CHEATS, "cheats", "damage_taken" },     { M_CHEATS, "cheats", "damage_dealt" },
    { M_CHEATS, "cheats", "infinite_magic" },   { M_CHEATS, "cheats", "infinite_rage" },
    { M_CHEATS, "cheats", "infinite_jumps" },   { M_CHEATS, "cheats", "auto_qte" },
    { M_CHEATS, "cheats", "orbs_gain" },        { M_CHEATS, "cheats", "max_orbs" },
    { M_GRAPHICS, "graphics", "fov" },          { M_GRAPHICS, "graphics", "photo_camera" },
    { M_GRAPHICS, "graphics", "camera_shake" },
    { M_GRAPHICS, "graphics", "scaling", 3 },   { M_GRAPHICS, "graphics", "sharpening" },
    { M_GRAPHICS, "graphics", "cas" },          { M_GRAPHICS, "graphics", "antialiasing" },
    { M_GRAPHICS, "graphics", "anisotropy" },   { M_GRAPHICS, "graphics", "vibrance" },
    { M_GRAPHICS, "graphics", "contrast" },     { M_GRAPHICS, "graphics", "deband" },
    { M_DISPLAY, "display", "show_fps" },       { M_DISPLAY, "display", "frame_cap", 3 },
    { M_DISPLAY, "display", "vsync" },          { M_DISPLAY, "display", "shader_hint" },
    { M_DISPLAY, "trophies", "notices" },       { M_DISPLAY, "system", "mute_background" },
    { M_CONTROLS, "input", "vibration" },       { M_CONTROLS, "input", "deadzone" },
};
enum { N_ITEMS = sizeof k_items / sizeof k_items[0] };

static int s_enabled, s_buttons;
static HANDLE s_wake;                /* the panel is to be drawn again */
static CRITICAL_SECTION s_lock;      /* over the next four */
static int s_tab, s_row[M_N];
static ULONGLONG s_dirty;            /* a change not yet in the file: since when */
static volatile LONG s_open;
static volatile LONG s_key_at;       /* when the window last had a key of the menu's (GetTickCount) */

extern "C" int gowa_menu_open(void) { return s_open; }

/* This session can change it as it runs. */
static int available(const Item& it)
{
    if (!strcmp(it.section, "display") && !strcmp(it.key, "frame_cap"))
        return !gowa_title_patch_on("unlock_fps") && !rsx_d3d12_backend_generating();
    if (!strcmp(it.key, "fov") || !strcmp(it.key, "photo_camera") || !strcmp(it.key, "camera_shake")) return 1;
    if (!strcmp(it.section, "graphics") || !strcmp(it.section, "display")) return rsx_d3d12_backend_live(it.section, it.key);
    return 1;
}

static int locked(const Item& it) { return it.tab == M_CHEATS && gowa_cheats_locked(); }

static int rows(int tab, int out[N_ITEMS])
{
    int n = 0;
    for (int i = 0; i < N_ITEMS; i++)
        if (k_items[i].tab == tab && available(k_items[i])) out[n++] = i;
    return n;
}

/* Which of the option's values it has now, -1 for one that is not among them. */
static int value_of(const Item& it, const gowa_option_info& o)
{
    if (!o.names) return ps3_settings_bool(it.section, it.key, NULL, !strcmp(o.def, "on"));
    const char* v = ps3_settings_str(it.section, it.key, NULL, o.def);
    for (int i = 0; i < o.n; i++)
        if (ps3_settings_ieq(o.values[i], v)) return i;
    double d;
    char c;
    if (sscanf(v, "%lf%c", &d, &c) == 1)   /* 0.240 for 0.24 */
        for (int i = 0; i < o.n; i++) {
            double k;
            if (sscanf(o.values[i], "%lf%c", &k, &c) == 1 && fabs(k - d) < 1e-6) return i;
        }
    return -1;
}

static void apply(const Item& it)
{
    if (!strcmp(it.section, "cheats")) gowa_cheats_apply();
    else if (!strcmp(it.section, "input")) ps3_pad_settings_changed();
    else if (!strcmp(it.key, "fov")) gowa_fov_changed();
    else if (!strcmp(it.key, "photo_camera")) gowa_photo_changed();
    else if (!strcmp(it.key, "camera_shake")) gowa_shake_changed();
    else if (!strcmp(it.key, "frame_cap")) gowa_frame_cap_changed();
    else if (strcmp(it.section, "trophies")) rsx_d3d12_backend_settings_changed();
}

static void change(const Item& it, int by, int round)
{
    gowa_option_info o;
    if (locked(it) || !gowa_option(it.section, it.key, &o)) return;
    const int n = it.most ? it.most : o.n;
    const int was = value_of(it, o);
    int i = was < 0 || was >= n ? 0 : was + by;
    if (i < 0) i = round ? n - 1 : 0;
    if (i >= n) i = round ? 0 : n - 1;
    if (i == was) return;
    ps3_settings_change(it.section, it.key, o.values[i]);
    apply(it);
    s_dirty = GetTickCount64();
}

static void act(int a)
{
    EnterCriticalSection(&s_lock);
    if (a == A_TOGGLE || (a == A_BACK && s_open)) {
        if (s_open || !gowa_photo_on()) InterlockedExchange(&s_open, !s_open);
    } else if (s_open) {
        int r[N_ITEMS];
        const int n = rows(s_tab, r);
        int& row = s_row[s_tab];
        if (row >= n) row = n ? n - 1 : 0;
        switch (a) {
        case A_UP: row = row ? row - 1 : n ? n - 1 : 0; break;
        case A_DOWN: row = row + 1 < n ? row + 1 : 0; break;
        case A_LEFT: if (n) change(k_items[r[row]], -1, 0); break;
        case A_RIGHT: if (n) change(k_items[r[row]], 1, 0); break;
        case A_NEXT: if (n) change(k_items[r[row]], 1, 1); break;
        case A_TAB_LEFT: s_tab = (s_tab + M_N - 1) % M_N; break;
        case A_TAB_RIGHT: s_tab = (s_tab + 1) % M_N; break;
        }
    }
    LeaveCriticalSection(&s_lock);
    SetEvent(s_wake);
}

/* ---------------------------------------------------------------------------
 * The pad and the keys
 * -----------------------------------------------------------------------*/
/* Every report of the pad, on the title's thread. Not 0: the title gets a pad at rest. */
static int menu_pad(const u16* button)
{
    static MenuButtons buttons;
    static ULONGLONG next;
    static int held, until_released;
    static unsigned last;
    const unsigned b = (button[CELL_PAD_BTN_OFFSET_DIGITAL1] & 0xFFu) | ((button[CELL_PAD_BTN_OFFSET_DIGITAL2] & 0xFFu) << 8);
    const ULONGLONG now = GetTickCount64();
    const int x = (int)(button[CELL_PAD_BTN_OFFSET_ANALOG_LEFT_X] & 0xFFu) - 128;
    const int y = (int)(button[CELL_PAD_BTN_OFFSET_ANALOG_LEFT_Y] & 0xFFu) - 128;
    if (s_enabled && menu_buttons(&buttons, s_buttons, b, x, y, now)) act(A_TOGGLE);
    if (!s_open) {   /* back in the game: what is still held was for the menu */
        last = b;
        held = A_NONE;
        if (until_released && b) return 1;
        until_released = 0;
        return 0;
    }
    if (!until_released) {   /* and what was held as it opened was for the game */
        until_released = 1;
        last = b;
    }
    const unsigned pressed = b & ~last;
    last = b;
    /* A key of the keyboard may be a button of the pad's as well: once is enough. */
    if (GetTickCount() - (DWORD)s_key_at < 700) { held = A_NONE; return 1; }

    const int circle = ps3_settings_ieq(ps3_settings_str("input", "enter_button", NULL, "cross"), "circle");
    if (pressed & (circle ? B_CROSS : B_CIRCLE)) { act(A_BACK); return 1; }
    if (pressed & (circle ? B_CIRCLE : B_CROSS)) act(A_NEXT);
    if (pressed & B_L1) act(A_TAB_LEFT);
    if (pressed & B_R1) act(A_TAB_RIGHT);

    const int sx = x > 70 ? 1 : x < -70 ? -1 : 0, sy = y > 70 ? 1 : y < -70 ? -1 : 0;
    const int way = b & B_UP ? A_UP : b & B_DOWN ? A_DOWN : b & B_LEFT ? A_LEFT : b & B_RIGHT ? A_RIGHT
                  : sy && abs(y) >= abs(x) ? (sy < 0 ? A_UP : A_DOWN) : sx ? (sx < 0 ? A_LEFT : A_RIGHT) : A_NONE;
    if (way != held) {
        held = way;
        next = now + 400;
        if (way) act(way);
    } else if (way && now >= next) {
        next = now + 110;
        act(way);
    }
    return 1;
}

static int pad_filter(const u16* button)
{
    if (!gowa_photo_on() && menu_pad(button)) return 1;
    return gowa_photo_pad(button);
}

/* A key pressed in the window, on its thread. Not 0: it was the menu's. */
static int menu_key(int vk)
{
    int a = A_NONE;
    if (vk == VK_F1) a = A_TOGGLE;
    else if (s_open)
        switch (vk) {
        case VK_UP: a = A_UP; break;
        case VK_DOWN: a = A_DOWN; break;
        case VK_LEFT: a = A_LEFT; break;
        case VK_RIGHT: a = A_RIGHT; break;
        case VK_RETURN: a = A_NEXT; break;
        case VK_ESCAPE: a = A_BACK; break;
        case VK_PRIOR: a = A_TAB_LEFT; break;
        case VK_NEXT: a = A_TAB_RIGHT; break;
        }
    if (!a) return 0;
    InterlockedExchange(&s_key_at, (LONG)GetTickCount());
    act(a);
    return 1;
}

/* ---------------------------------------------------------------------------
 * The panel
 * -----------------------------------------------------------------------*/
enum : uint32_t { C_BG = 0x120A1C, C_ROW = 0x2C1C42, C_LINE = 0x3B2556, C_TEXT = 0xF4EAD6, C_MUTED = 0xBBA9C8,
                  C_DIM = 0x7C6A8C, C_GOLD = 0xFFCC6A };

struct Canvas {
    HDC dc = NULL;
    HBITMAP bmp = NULL;
    uint32_t* px = NULL;   /* 0x00RRGGBB */
    int w = 0, h = 0;
    std::vector<uint32_t> out;
};

/* Drawn at twice its size and brought down by the average of four: GDI fits small letters to whole pixels, which spaces
 * them unevenly. */
enum { FINE = 2 };
static float s_u;          /* the drawing's pixels to a unit: the window's height is 720 */
static int U(float v) { return (int)lroundf(v * s_u); }

static std::wstring wide(const char* s)
{
    wchar_t b[1024];
    const int n = MultiByteToWideChar(CP_UTF8, 0, s ? s : "", -1, b, 1024);
    return n > 0 ? std::wstring(b, (size_t)n - 1) : std::wstring();
}

/* How much of the pixel (x, y) a box with round corners covers. */
static float cover(int x, int y, const RECT& r, float rad)
{
    const float px = (float)x + 0.5f, py = (float)y + 0.5f;
    const float dx = fmaxf(fmaxf((float)r.left + rad - px, px - ((float)r.right - rad)), 0.0f);
    const float dy = fmaxf(fmaxf((float)r.top + rad - py, py - ((float)r.bottom - rad)), 0.0f);
    const float c = rad + 0.5f - sqrtf(dx * dx + dy * dy);
    return c < 0.0f ? 0.0f : c > 1.0f ? 1.0f : c;
}

static void box(Canvas& c, RECT r, uint32_t rgb, float rad)
{
    GdiFlush();
    for (int y = r.top < 0 ? 0 : r.top; y < r.bottom && y < c.h; y++)
        for (int x = r.left < 0 ? 0 : r.left; x < r.right && x < c.w; x++) {
            const float a = cover(x, y, r, rad);
            uint32_t& p = c.px[(size_t)y * c.w + x];
            uint32_t v = 0;
            for (int s = 0; s < 24; s += 8)
                v |= (uint32_t)lroundf((float)((p >> s) & 255) * (1.0f - a) + (float)((rgb >> s) & 255) * a) << s;
            p = v;
        }
}

static HFONT font(float size, int weight)
{
    return CreateFontW(-U(size), 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                       ANTIALIASED_QUALITY, DEFAULT_PITCH | FF_SWISS, rsx_ui_font_w());
}

static int text_w(Canvas& c, HFONT f, const std::wstring& s)
{
    SelectObject(c.dc, f);
    SIZE z = { 0, 0 };
    GetTextExtentPoint32W(c.dc, s.c_str(), (int)s.size(), &z);
    return z.cx;
}

static void text(Canvas& c, HFONT f, const std::wstring& s, RECT r, uint32_t rgb, UINT how)
{
    SelectObject(c.dc, f);
    SetBkMode(c.dc, TRANSPARENT);
    SetTextColor(c.dc, RGB((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255));
    DrawTextW(c.dc, s.c_str(), (int)s.size(), &r, how | DT_NOPREFIX);
}

/* The drawing's size: the renderer's units first (scale). 0: no memory for it. */
static int canvas(Canvas& c, int w, int h)
{
    if (w != c.w || h != c.h) {
        if (c.bmp) { DeleteDC(c.dc); DeleteObject(c.bmp); }
        BITMAPINFO bi;
        memset(&bi, 0, sizeof bi);
        bi.bmiHeader.biSize = sizeof bi.bmiHeader;
        bi.bmiHeader.biWidth = w;
        bi.bmiHeader.biHeight = -h;
        bi.bmiHeader.biPlanes = 1;
        bi.bmiHeader.biBitCount = 32;
        c.dc = CreateCompatibleDC(NULL);
        c.bmp = CreateDIBSection(c.dc, &bi, DIB_RGB_COLORS, (void**)&c.px, NULL, 0);
        if (!c.bmp) { DeleteDC(c.dc); c.w = c.h = 0; return 0; }
        SelectObject(c.dc, c.bmp);
        c.w = w;
        c.h = h;
        c.out.resize((size_t)(w / FINE) * (h / FINE));
    }
    return 1;
}

static int scale(void)
{
    const u32 vh = rsx_d3d12_backend_view_height();
    if (!vh) return 0;
    s_u = (float)vh / 720.0f;
    if (s_u < 0.75f) s_u = 0.75f;
    if (s_u > 1.8f) s_u = 1.8f;
    s_u *= FINE;
    return (int)vh;
}

/* To the renderer, with round corners; what is above top is left clear. solid: how much of the ground hides the picture,
 * what is written on it always does. */
static void hand_over(Canvas& c, int top, float solid)
{
    GdiFlush();
    const int w = c.w, ow = c.w / FINE, oh = c.h / FINE;
    const RECT all = { 0, top / FINE, ow, oh };
    for (int y = 0; y < oh; y++)
        for (int q = 0; q < ow; q++) {
            uint32_t sum[3] = { 0, 0, 0 };
            for (int k = 0; k < FINE * FINE; k++) {
                const uint32_t p = c.px[(size_t)(y * FINE + k / FINE) * w + q * FINE + k % FINE];
                for (int s = 0; s < 3; s++) sum[s] += (p >> (16 - 8 * s)) & 255;
            }
            float ink = 0.0f;       /* how far from the ground's colour: the text and its edges */
            for (int s = 0; s < 3; s++) {
                const float d = ((float)sum[s] / (FINE * FINE) - (float)((C_BG >> (16 - 8 * s)) & 255)) / 150.0f;
                if (d > ink) ink = d < 1.0f ? d : 1.0f;
            }
            const float a = cover(q, y, all, 12.0f * s_u / FINE) * (solid + (0.94f - solid) * ink), k = a / (FINE * FINE);
            c.out[(size_t)y * ow + q] = (uint32_t)(a * 255.0f + 0.5f) << 24 | (uint32_t)((float)sum[2] * k) << 16 |
                                        (uint32_t)((float)sum[1] * k) << 8 | (uint32_t)((float)sum[0] * k);
        }
    rsx_d3d12_backend_panel(c.out.data(), (u32)ow, (u32)oh);
}

static void paint(Canvas& c)
{
    if (!scale()) return;
    const int w = U(500) & ~(FINE - 1), h = U(612) & ~(FINE - 1);
    if (!canvas(c, w, h)) return;
    for (int i = 0; i < w * h; i++) c.px[i] = C_BG;

    HFONT ft = font(19, FW_SEMIBOLD), fr = font(15, FW_NORMAL), fb = font(15, FW_SEMIBOLD), fs = font(12.5f, FW_NORMAL);
    const HGDIOBJ was = SelectObject(c.dc, fr);
    const int m = U(24);
    const UINT one = DT_SINGLELINE | DT_VCENTER | DT_END_ELLIPSIS;

    EnterCriticalSection(&s_lock);
    text(c, ft, L"Ascension-R", { m, U(14), w - m, U(44) }, C_GOLD, one);
    text(c, fs, L"L1  R1    PgUp  PgDn", { m, U(14), w - m, U(44) }, C_DIM, one | DT_RIGHT);

    int x = m;
    for (int t = 0; t < M_N; t++) {
        const std::wstring s = wide(T(k_tabs[t]));
        const int tw = text_w(c, fb, s);
        text(c, fb, s, { x, U(50), x + tw + 4, U(76) }, t == s_tab ? C_TEXT : C_DIM, DT_SINGLELINE | DT_VCENTER);
        if (t == s_tab) box(c, { x, U(78), x + tw, U(81) }, C_GOLD, s_u);
        x += tw + U(26);
    }
    box(c, { m, U(84), w - m, U(85) }, C_LINE, 0);

    int r[N_ITEMS];
    const int n = rows(s_tab, r);
    if (s_row[s_tab] >= n) s_row[s_tab] = n ? n - 1 : 0;
    const Item* on = NULL;
    const float pitch = n > 10 ? 362.0f / (float)n : 36.0f;   /* down to the line above the option's text */
    for (int i = 0; i < n; i++) {
        const Item& it = k_items[r[i]];
        gowa_option_info o;
        if (!gowa_option(it.section, it.key, &o)) continue;
        const int chosen = i == s_row[s_tab], off = locked(it);
        const int y0 = U(94 + pitch * (float)i), y1 = y0 + U(pitch - 2.0f);
        if (chosen) {
            on = &it;
            box(c, { m - U(10), y0, w - m + U(10), y1 }, C_ROW, 6.0f * s_u);
        }
        const int v = value_of(it, o);
        const std::wstring vs = wide(v < 0 ? ps3_settings_str(it.section, it.key, NULL, o.def)
                                           : o.names ? T(o.names[v]) : v ? T("On") : T("Off"));
        const int last = (it.most ? it.most : o.n) - 1;
        const int arrow = U(16), vw = text_w(c, fb, vs);
        int right = w - m;
        if (chosen && !off) {
            text(c, fb, L"\u203A", { right - arrow, y0, right, y1 }, v < last ? C_GOLD : C_DIM, DT_SINGLELINE | DT_VCENTER | DT_RIGHT);
            text(c, fb, L"\u2039", { right - 2 * arrow - vw, y0, right - arrow - vw, y1 }, v > 0 ? C_GOLD : C_DIM, DT_SINGLELINE | DT_VCENTER);
        }
        right -= arrow;
        text(c, fb, vs, { right - vw - 2, y0, right, y1 }, off ? C_DIM : chosen ? C_GOLD : C_TEXT, DT_SINGLELINE | DT_VCENTER | DT_RIGHT);
        text(c, fr, wide(T(o.label)), { m, y0, right - vw - arrow, y1 }, off ? C_DIM : C_TEXT, one);
    }

    box(c, { m, U(460), w - m, U(461) }, C_LINE, 0);
    gowa_option_info o;
    if (on && gowa_option(on->section, on->key, &o)) {
        const char* d = locked(*on) ? T("Cheats are off since the game went online for multiplayer. They come back at the next start.")
                                    : o.desc ? T(o.desc) : "";
        text(c, fs, wide(d), { m, U(468), w - m, U(574) }, C_MUTED, DT_WORDBREAK | DT_END_ELLIPSIS | DT_EDITCONTROL);
    }
    text(c, fs, wide(s_buttons == MENU_BY_L3 ? T("Changes are kept. F1, Esc or L3 held goes back to the game.")
                     : s_buttons == MENU_BY_NONE ? T("Changes are kept. F1 or Esc goes back to the game.")
                                                 : T("Changes are kept. F1, Esc or L3 + Select goes back to the game.")), { m, U(580), w - m, U(604) }, C_DIM, one);
    LeaveCriticalSection(&s_lock);

    hand_over(c, 0, 0.94f);
    SelectObject(c.dc, was);
    DeleteObject(ft); DeleteObject(fr); DeleteObject(fb); DeleteObject(fs);
}

/* ---------------------------------------------------------------------------
 * Who is online, while the game looks for a match (issue #122)
 *
 * Its search says nothing of how many there are to find; the launcher does, behind the game. The node writes what our
 * game does and the players it knows of (gowa_online_players). Those with other multiplayer data are counted apart:
 * the game never puts them in a match with ours.
 * -----------------------------------------------------------------------*/
struct Search {
    int quick, mode, least, most;
    char name[20];
};

struct Online {
    int searching, known, online, looking, other;   /* known: the node's first look is over, or it found somebody */
    int ours, n;                                    /* our search has reached the node; the other players' in who */
    Search who[4];
};

/* What a search is for (mp_sam.py KNOWN_MODES), in our words: the game's names for its modes are in its own language. */
static std::string search_text(const Search& s)
{
    if (s.quick) return T("Quick Play, any mode");
    const char* mode = s.mode == 1 || s.mode == 2 ? T("Teams") : s.mode == 3 || s.mode == 4 ? T("Free for all") :
                       s.mode == 5 ? T("Capture the flag") : s.mode == 6 ? T("Two against the gods") :
                       s.mode == 10 ? T("One on one") : T("Another mode");
    if (s.mode == 6 || s.mode == 10) return mode;
    char n[16], b[160];
    snprintf(n, sizeof n, s.least == s.most ? "%d" : "%d-%d", s.least, s.most);
    snprintf(b, sizeof b, T("%s, %s players"), mode, n);
    return b;
}

static Online online_of(const char* p)
{
    Online o = {};
    while (*p) {
        const char* e = strchr(p, '\n');
        const std::string line(p, e ? (size_t)(e - p) : strlen(p));
        std::string f[6];
        size_t at = 0;
        for (int k = 0; k < 6 && at != std::string::npos; k++) {
            const size_t t = line.find('\t', at);
            f[k] = line.substr(at, t == std::string::npos ? t : t - at);
            at = t == std::string::npos ? t : t + 1;
        }
        if (f[0] == "me") {
            o.known = f[1] != "?";
            o.searching = f[2] == "searching";
        } else if (f[0] == "search") {
            Search s = { f[1] == "quick", atoi(f[2].c_str()), atoi(f[3].c_str()), atoi(f[4].c_str()), {} };
            snprintf(s.name, sizeof s.name, "%s", f[5].c_str());
            if (!s.name[0]) o.ours = 1;
            else if (o.n++ < 4) o.who[o.n - 1] = s;
        } else if (f[0] == "player") {
            o.known = 1;
            if (f[4] == "other") o.other++;
            else o.online++, o.looking += f[1] == "searching";
        }
        if (!e) break;
        p = e + 1;
    }
    return o;
}

/* At the left edge, under the middle, clear of the game's own menu there and of its line of buttons. */
static void paint_online(Canvas& c, const Online& o)
{
    const int vh = scale();
    if (!vh) return;
    std::wstring line[9];
    int n = 0;
    wchar_t b[160];
    const auto add = [&](const char* format, int count) {
        swprintf(b, 160, wide(format).c_str(), count);
        line[n++] = b;
    };
    const auto row_of = [&](const char* who, const Search& s) {
        line[n++] = wide((std::string(who) + ": " + search_text(s)).c_str());
    };
    if (!o.known) {
        line[n++] = wide(T("Looking for players"));
    } else {
        add(T("Players online: %d, with you"), o.online + 1);
        add(T("Looking for a match: %d"), (o.looking > o.n ? o.looking : o.n) + o.ours);
    }
    for (int i = 0; i < o.n && i < 4; i++) row_of(o.who[i].name, o.who[i]);
    if (o.n > 4) add(T("and %d more"), o.n - 4);
    if (o.known && o.other && !o.online) add(T("With other multiplayer data: %d"), o.other);
    HFONT fb = font(15, FW_SEMIBOLD), fr = font(13.5f, FW_NORMAL);
    if (!canvas(c, U(100) & ~(FINE - 1), U(100) & ~(FINE - 1))) { DeleteObject(fb); DeleteObject(fr); return; }   /* a dc to measure with */
    HGDIOBJ was = SelectObject(c.dc, fr);
    int w = 0;
    for (int i = 0; i < n; i++) {
        const int k = text_w(c, i ? fr : fb, line[i]);
        if (k > w) w = k;
    }
    SelectObject(c.dc, was);
    const int m = U(14), row = U(21), note = 2 * U(9) + n * row;
    /* The panel's middle is the picture's: a clear part over the note brings that down to two thirds of it. */
    const int top = (vh * FINE / 3) & ~(FINE - 1);
    if (canvas(c, (w + 2 * m + FINE) & ~(FINE - 1), (top + note) & ~(FINE - 1))) {
        for (int i = 0; i < c.w * c.h; i++) c.px[i] = C_BG;
        was = SelectObject(c.dc, fr);
        for (int i = 0; i < n; i++)
            text(c, i ? fr : fb, line[i], { m, top + U(9) + i * row, c.w - m / 2, top + U(9) + (i + 1) * row },
                 i ? C_TEXT : C_GOLD, DT_SINGLELINE | DT_VCENTER);
        hand_over(c, top, 0.5f);
        SelectObject(c.dc, was);
    }
    DeleteObject(fb);
    DeleteObject(fr);
}

static DWORD WINAPI painter(LPVOID)
{
    enum { NOTHING, MENU, ONLINE };
    Canvas c;
    int shown = NOTHING;
    u32 vh = 0;
    Online was = {};
    const int online = gowa_online_mode() == 3;
    for (;;) {
        const DWORD why = WaitForSingleObject(s_wake, s_open || s_dirty ? 300 : online ? 1000 : INFINITE);
        const u32 now_vh = rsx_d3d12_backend_view_height();
        Online now = {};
        if (online && !s_open) {
            char t[8192];
            gowa_online_players(t, sizeof t);
            now = online_of(t);
        }
        if (s_open) {
            if (why == WAIT_OBJECT_0 || now_vh != vh || shown != MENU) paint(c);
            shown = MENU;
        } else if (now.searching) {
            if (shown != ONLINE || now_vh != vh || memcmp(&now, &was, sizeof now)) paint_online(c, now);
            shown = ONLINE;
            was = now;
        } else if (shown != NOTHING) {
            rsx_d3d12_backend_panel(NULL, 0, 0);
            shown = NOTHING;
        }
        vh = now_vh;
        EnterCriticalSection(&s_lock);
        const int save = s_dirty && (!s_open || GetTickCount64() - s_dirty >= 1500);
        if (save) s_dirty = 0;
        LeaveCriticalSection(&s_lock);
        if (save && ps3_settings_keep() != 0)
            fprintf(stderr, "[menu] the settings file could not be written: the changes last until the game closes\n");
    }
}

extern "C" void gowa_menu_start(void)
{
    gowa_photo_start();
    gowa_shake_start();
    s_enabled = ps3_settings_bool("system", "game_menu", "GOWA_GAME_MENU", 1);
    const char* by = ps3_settings_str("system", "menu_buttons", "GOWA_MENU_BUTTONS", "l3");
    s_buttons = ps3_settings_ieq(by, "l3_select") ? MENU_BY_L3_SELECT : ps3_settings_ieq(by, "off") ? MENU_BY_NONE : MENU_BY_L3;
    ps3_pad_set_filter(pad_filter);
    if (!s_enabled && gowa_online_mode() != 3) return;
    i18n_set(ps3_settings_str("launcher", "language", "GOWA_LAUNCHER_LANG", "auto"));
    InitializeCriticalSection(&s_lock);
    s_wake = CreateEventW(NULL, FALSE, FALSE, NULL);
    HANDLE h = s_wake ? CreateThread(NULL, 0, painter, NULL, 0, NULL) : NULL;
    if (!h) { s_enabled = 0; return; }
    CloseHandle(h);
    if (!s_enabled) return;       /* the thread is for who is online alone */
    rsx_d3d12_backend_key_hook(menu_key);
    fprintf(stderr, "[gowa] menu over the game: F1%s\n", s_buttons == MENU_BY_L3 ? ", or L3 held" :
            s_buttons == MENU_BY_L3_SELECT ? ", or L3 + Select" : "");
}
