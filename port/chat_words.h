/*
 * Ascension-R -- the chat's quick messages (game_menu.cpp, launcher.cpp)
 *
 * They go out in English, as anything else that is written, and each player reads them in the launcher's language.
 */
#ifndef GOWA_CHAT_WORDS_H
#define GOWA_CHAT_WORDS_H

#include "i18n.h"
#include <string.h>

static const char* const k_chat_words[] = {
    "Hello!", "Who wants to play?", "I am ready", "One moment, please", "Good game!", "One more match?", "Thank you!",
    "I have to go, bye!",
};
enum { N_CHAT_WORDS = sizeof k_chat_words / sizeof k_chat_words[0] };

/* A message as it is shown. */
static inline const char* chat_words(const char* text)
{
    for (int i = 0; i < N_CHAT_WORDS; i++)
        if (!strcmp(text, k_chat_words[i])) return T(k_chat_words[i]);
    return text;
}

#endif
