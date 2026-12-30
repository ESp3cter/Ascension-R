/*
 * Ascension-R -- the controller buttons that open and close the menu over the game (game_menu.cpp)
 *
 * In multiplayer a click of L3 starts a run (issue #126), and L3 often stays down while the left stick is pushed. So a
 * hold in which the stick has moved is the game's, until L3 is let go. L3 with R3 is a move of the game's own.
 */
#ifndef GOWA_MENU_BUTTONS_H
#define GOWA_MENU_BUTTONS_H

enum { MENU_BY_L3, MENU_BY_L3_SELECT, MENU_BY_NONE };   /* system.menu_buttons */
enum { MENU_B_SELECT = 0x01, MENU_B_L3 = 0x02 };
enum { MENU_HOLD_MS = 500, MENU_STICK = 40 };           /* of 128: over a worn stick's drift, under a walk */

struct MenuButtons {
    unsigned long long since;   /* L3 is down since then; 0: it is up */
    int spent;                  /* this hold has done its work, or is the game's */
};

/* One report of the pad: its buttons, the left stick from its middle, the time in ms. 1: open the menu, or close it. */
static inline int menu_buttons(MenuButtons* s, int by, unsigned b, int x, int y, unsigned long long now)
{
    if (!(b & MENU_B_L3)) {
        s->since = 0;
        s->spent = 0;
        return 0;
    }
    if (!s->since) s->since = now ? now : 1;
    if (s->spent) return 0;
    if (by == MENU_BY_L3_SELECT) return b == (MENU_B_L3 | MENU_B_SELECT) ? (s->spent = 1) : 0;
    if (by != MENU_BY_L3) return 0;
    if (b != MENU_B_L3 || x > MENU_STICK || x < -MENU_STICK || y > MENU_STICK || y < -MENU_STICK) {
        s->spent = 1;
        return 0;
    }
    return now - s->since >= MENU_HOLD_MS ? (s->spent = 1) : 0;
}

#endif
