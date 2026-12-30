/* The controller buttons of the menu over the game (port/menu_buttons.h), report by report. Run by test_menu_buttons.py. */
#include "../port/menu_buttons.h"
#include <stdio.h>

static int fails;
#define CHECK(c) do { if (!(c)) { printf("line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static MenuButtons s;
static unsigned long long now = 1000;

/* The pad held like that for ms, a report each 16: how many times the menu opens or closes. */
static int held(int by, unsigned b, int x, int y, int ms)
{
    int n = 0;
    for (int t = 0; t < ms; t += 16, now += 16) n += menu_buttons(&s, by, b, x, y, now);
    return n;
}
static void up(void) { held(MENU_BY_L3, 0, 0, 0, 32); }

int main(void)
{
    enum { L3 = MENU_B_L3, SEL = MENU_B_SELECT, R3 = 0x04, CROSS = 0x4000 };
    /* L3 alone, the stick at rest or drifting a little: once a hold. */
    CHECK(held(MENU_BY_L3, L3, 0, 0, 450) == 0); up();
    CHECK(held(MENU_BY_L3, L3, 0, 0, 3000) == 1); up();
    CHECK(held(MENU_BY_L3, L3, -30, 25, 600) == 1); up();
    /* A run: the stick already pushed, or pushed after the click, or let go with L3 still down. */
    CHECK(held(MENU_BY_L3, L3, 0, -127, 3000) == 0); up();
    CHECK(held(MENU_BY_L3, L3, 90, 0, 3000) == 0); up();
    CHECK(held(MENU_BY_L3, L3, 0, 0, 200) + held(MENU_BY_L3, L3, 0, -100, 500) + held(MENU_BY_L3, L3, 0, 0, 3000) == 0);
    up();
    CHECK(held(MENU_BY_L3, L3, 0, 0, 600) == 1); up();          /* and the next hold is a new one */
    /* With another button it is the game's: its own L3 + R3, or a jump. */
    CHECK(held(MENU_BY_L3, L3 | R3, 0, 0, 2000) + held(MENU_BY_L3, L3, 0, 0, 2000) == 0); up();
    CHECK(held(MENU_BY_L3, L3 | CROSS, 0, 0, 2000) == 0); up();
    /* L3 + Select: at once, whatever the stick does, and once; L3 alone never. */
    CHECK(held(MENU_BY_L3_SELECT, L3, 0, 0, 3000) == 0);
    CHECK(held(MENU_BY_L3_SELECT, L3 | SEL, 0, -127, 16) == 1);
    CHECK(held(MENU_BY_L3_SELECT, L3 | SEL, 0, 0, 2000) == 0); up();
    CHECK(held(MENU_BY_L3_SELECT, SEL, 0, 0, 1000) == 0);
    CHECK(held(MENU_BY_L3_SELECT, L3 | SEL | R3, 0, 0, 1000) == 0); up();
    /* None. */
    CHECK(held(MENU_BY_NONE, L3, 0, 0, 3000) + held(MENU_BY_NONE, L3 | SEL, 0, 0, 3000) == 0);
    printf(fails ? "%d failed\n" : "ok\n", fails);
    return fails != 0;
}
