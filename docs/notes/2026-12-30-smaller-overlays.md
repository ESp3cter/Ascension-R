# Smaller overlays

The frame rate panel lay over the multiplayer's list of players, which the game has in the same corner, and over the
text that says what a match is about. The note on the search screen had up to nine lines.

- **The panel** (`ov_render_neon`) shows what it did, in two columns of five rows: 185 x 61 font pixels, a font pixel
  1.4 lines of 720 rounded to whole pixels. That is about 15% of the picture's width and 8% of its height at 720 lines,
  19% and 11% at 1080; it was 18% and 31%. Its ground lets half of the picture through, and the text has a
  shadow. The caption under the graph and the scan lines are gone: at this size they only made it harder to read. In
  windows of 1850 lines and more the image is drawn at twice its size, so it still fits its texture.
- **In the lobby** it is lower, between the list of players and "Next stage". The game says when: its log function, empty
  in the release build but still called, gets "enter lobby", "exit lobby" and "switch to shell game mode"
  (`gowa_game_log`, by the formats' addresses). So it also holds with a host, where the node knows nothing.
- **The note** no longer repeats our own search; the count has us in it. Up to four others and what they look for stay.
  Players with other multiplayer data are only named when nobody else is online. Its ground is half see-through.

Looked at in the lobby, while searching, before a match and in one, at 1280x720 and 1920x1080. Not at 1440 lines or more.
