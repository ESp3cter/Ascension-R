/*
 * Ascension-R -- what the port knows of the title's camera and of Kratos, for the parts that go by them
 */
#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* The player has the game in hand: not a load, a menu's backdrop or an in-engine cinematic (ultrawide.cpp). */
int gowa_in_play(void);
/* cam: one of the cameras that draw the world, not a menu's or the HUD's (ultrawide.cpp). */
int gowa_is_play_camera(uint32_t cam);
/* Kratos, the creature; 0 between levels and in the title's menu (cheats.cpp). */
uint32_t gowa_hero(void);
/* Kratos or another who fights, not a thing of the level (cheats.cpp). */
int gowa_fighter(uint32_t creature);
/* Where Kratos stands; 0 when there is none (cheats.cpp). */
int gowa_hero_position(float at[3]);

/* graphics.camera_shake read (camera_shake.cpp). */
void gowa_shake_start(void);
/* display.hud_health, hud_rage and hud_combo read (hud.cpp). */
void gowa_hud_start(void);

/* The photo camera (photo_camera.cpp): its settings read, never again until the next start, and its field of view over
 * the title's. */
void gowa_photo_start(void);
void gowa_photo_off(void);
float gowa_photo_zoom(void);

#ifdef __cplusplus
}
#endif
