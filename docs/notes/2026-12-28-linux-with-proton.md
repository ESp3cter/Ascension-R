# Linux with Proton: a setup script, and what Wine does differently

The Windows program run with Proton, not a native port. `packaging/linux/Ascension-R-linux.sh` sets it up without
root: umu-launcher's zipapp and GE-Proton at fixed versions with their SHA-256 in the script, the latest Kit from
GitHub with the SHA-256 the release's API gives, everything in `~/.local/share/ascension-r`. `portable.txt` keeps the
settings and saves beside the program, so Proton's Windows folder can be made again. The launcher's Update button
updates the program; a newer script brings a newer Proton.

Tried in WSL (Ubuntu 24.04, umu 1.4.4, GE-Proton11-20, Steam Runtime 4) with Mesa's software driver. There is no
Linux PC with a graphics card here: 3D scenes at speed, controllers, the Steam Deck, FSR 4, DLSS and frame generation
are for testers.

## What differed, and what is done about it

- **RPCS3's `--decrypt` hung on GOWA.SELF.** It opens a console and reads the KLIC there; on Windows a redirected
  standard input still wins, on Wine it does not. `run_typed` (game_prepare.cpp) starts it with a hidden console,
  attaches to it and types the keys, then Ctrl+Z.
- **No `tar.exe`**, which unpacks the RPCS3 download (.7z). On Wine 7-Zip's `7zr.exe` comes with it, from 7-Zip's own
  release, SHA-256 checked.
- **Downloads in parts got a 404** from the second piece on: after a redirection to another host Wine's WinHTTP
  connection handle stays on that host. Each piece has a handle of its own now. The Update button uses the same code,
  so 0.7.0 and older cannot update themselves on Linux.
- **`games.yml` of the Linux RPCS3** has paths from `/`. They are under `Z:`.
- **The search** walked every drive letter: `Z:` is the whole system, `/proc` and `/sys` with it, and Proton's `X:` is
  the home folder again. It now looks in the folders the Linux RPCS3 uses (Flatpak's too), the home folder, and where
  games are put and disks are mounted. Wine shows Linux's symbolic links as reparse points, which the search passes.
- **Fonts.** Neither of Windows' icon fonts is there: the launcher draws its pixel icons. Wine has a family called
  "Segoe UI" that is Times: texts take Arial there (`rsx_ui_font`).

`GOWA_ON_WINE=1` takes the same ways on Windows, for the tests.

## Worth knowing

- The Kit builds the same `ascension_game.dll`, byte for byte, as on Windows.
- A program's output does not come through umu: `cmd /c start /wait /b Ascension-R.exe ... > file` in a .bat shows it.
- Ubuntu 23.10 and later let only programs with an AppArmor profile make user namespaces, which Proton's runtime needs.
  The script checks and prints the commands for Ubuntu's own profile for bubblewrap; it never runs sudo.
- vkd3d-proton says it cannot do one texture clamp exactly (`MinResourceLOD`): textures are the first thing to compare.
