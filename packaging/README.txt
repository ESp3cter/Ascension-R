Ascension-R @VERSION@ @RELEASE@

A native Windows port of God of War: Ascension (PS3, version 1.12: the digital US release NPUA80918, or the European, US
or Asian disc), made by static recompilation.
https://github.com/rigaz29/Ascension-R

This download holds none of the game's assets. You need your own copy of the game and its license.
This is an alpha: it has not been played from start to finish.


WHAT YOU NEED

- Windows 10 or 11, 64-bit.
- A CPU with AVX2 and FMA, and a GPU with Direct3D 12.
@KIT_CPU@
@KIT_NEEDS@
- Your copy of the game, updated to version 1.12, one of:
  - the digital US release NPUA80918: the folder of an RPCS3 install (dev_hdd0\game\NPUA80918), or an unpacked PKG,
    and its license file (.rap), which the launcher finds in that RPCS3;
  - the European disc BCES01741: a decrypted dump of the disc in a folder (an ISO has to be opened and all of it copied
    out), and its updates installed in RPCS3 (dev_hdd0\game\BCES01741). No .rap: the key is in the update itself.
    The US disc BCUS98232 and the Asian disc BCAS25016 are taken the same way, their updates in dev_hdd0\game\<id>.
  It has to be whole: the launcher checks the game's files before it decrypts or builds anything, and says which are
  missing.
- RPCS3, once, to decrypt your copy of the game. If you do not have it, the launcher offers to download the official
  build and removes it afterwards. RPCS3 needs the Microsoft Visual C++ Redistributable (x64).


FIRST START

1. Unpack this whole folder anywhere and start Ascension-R.exe.
2. In the System tab, pick the game's folder with Browse, or let Auto detect find it.
3. If the game still has to be decrypted, the same row says what is missing. Choose rpcs3.exe or press Download RPCS3,
   and choose the .rap file if it asks for one. Your game's folder and your RPCS3 are only read.
4. Press Play. The first start of each version builds the game's vertex shaders on a screen of its own, a minute or two
   the first time. The other shaders are built the first time they are needed, so expect some stutter at first.


ON LINUX (BETA)

linux/Ascension-R-linux.sh sets this program up with Proton: it is not a native Linux version. The script is on the
release's page too, and is all you need to download. In a terminal, as yourself (no root):

  bash Ascension-R-linux.sh

It downloads GE-Proton, umu-launcher and the latest Ascension-R, checks them, puts everything in
~/.local/share/ascension-r and makes an entry in the applications menu. It needs about 9 GB, a 64-bit distribution with
Python 3.10 or newer, and your graphics card's Vulkan driver. "steam" after the script's name adds it to Steam, for the
Steam Deck's Gaming Mode; "uninstall" removes it and keeps your saves; --help lists the rest. In the launcher your own
files are under Z:. The launcher's Update button works there as on Windows.


CONTROLLERS

Xbox controllers and other XInput pads, and through SDL3 the DualShock 4, the DualSense, Switch controllers and many
others. A DualShock 3 needs a driver such as DsHidMini. "Controller API" in the Controls tab chooses what reads them;
with DS4Windows running, set it to XInput, or the same controller counts twice.

The button icons in the game are those of what you play with: Xbox, PlayStation, Nintendo or the keys of the keyboard.
"Button icons" in the Controls tab keeps one of them; choose PlayStation for a controller that goes through DS4Windows
or Steam.


@KIT@
WHERE YOUR FILES GO

Settings, saves, shaders and logs are in %LOCALAPPDATA%\Ascension-R. To keep them in this folder instead, put an empty
file named portable.txt beside Ascension-R.exe. On that folder's first start the program offers to copy your files
from %LOCALAPPDATA%\Ascension-R into it, so the game is not decrypted and built again and your saves come along.

Started from RecompLauncher, the program keeps them all in the recompdata folder beside Ascension-R.exe, portable.txt
or not. Start it from there each time: on its own it uses the folders above.

In the System tab, Export zip packs your saves into a zip file, and Import zip restores save folders (containing
PARAM.SFO) from a zip after asking and making a safety backup in save-backups\ beside your savedata folder.


TO UPDATE

The launcher says when a new version is out (it asks GitHub at most every six hours; Check for updates, in its System
tab, turns that off). When the release includes a verified Kit zip, click Update on the Play tab to download, verify its
SHA-256, and install it automatically; the launcher restarts and keeps your settings, saves, mods and portable.txt.

You can also unpack the new version over this folder by hand: that is all it takes. Your settings, saves and shaders,
and what the launcher made from your game, are in %LOCALAPPDATA%\Ascension-R (see WHERE YOUR FILES GO), and the new
version takes them from there: do not delete that folder, your saves are in it.

If this folder has ascension-r.ini or a gamedata folder beside Ascension-R.exe (portable.txt, or a settings file put
here), your files are in this folder instead: unpack over it, and do not delete it. Otherwise a new folder works too,
and the old one can go once the new one runs.
@KIT_UPDATE@


IF SOMETHING GOES WRONG

"Report a problem" in the launcher makes a zip of the logs, with your paths hidden and no game files. Attach it to an
issue at https://github.com/rigaz29/Ascension-R/issues
The report names DLLs of other programs in the game (ReShade, OptiScaler, overlays): they can break the picture or
crash it, so try without them first. For the US and Asian discs it lists the game archives' names, sizes and checksums,
and those of the files multiplayer plays from.


LICENSES

See the licenses folder, and THIRD-PARTY.txt in it first.
