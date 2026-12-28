#!/usr/bin/env bash
# Ascension-R on Linux: one script that sets the Windows program up with Proton, in one folder of your home.
#
#   bash Ascension-R-linux.sh              set it up (or repair it), then start it
#   bash Ascension-R-linux.sh start        start it
#   bash Ascension-R-linux.sh steam        add it to Steam (for the Steam Deck's Gaming Mode)
#   bash Ascension-R-linux.sh uninstall    remove it; your saves, settings, mods and screenshots are kept
#
#   --dir FOLDER   where it goes (default ~/.local/share/ascension-r); say it again with each command
#   --kit FILE     take the program from this Ascension-R-<version>-kit-win64.zip, not from GitHub
#   --yes          do not ask, and do not start it at the end
#
# What it downloads: Ascension-R's latest release and umu-launcher (GitHub), GE-Proton (GitHub), and through umu the
# Steam Runtime (Valve, into ~/.local/share/umu). Each file from GitHub is checked against its SHA-256. It needs no
# root, never runs sudo, and changes nothing outside that folder but one menu entry and what you say yes to.
set -u

UMU_VERSION=1.4.4
UMU_URL=https://github.com/Open-Wine-Components/umu-launcher/releases/download/$UMU_VERSION/umu-launcher-$UMU_VERSION-zipapp.tar
UMU_SHA256=eb590691841f7fad3fc3ad8fd5db4ccb87849fe7948e62b28ece7a4ee48cc851
PROTON=GE-Proton11-20-x86_64
PROTON_URL=https://github.com/GloriousEggroll/proton-ge-custom/releases/download/GE-Proton11-20/$PROTON.tar.gz
PROTON_SHA256=7a5212a5ef8329daebd726afa45db6281f8e9d7d7b1f9da17db3020f8c22bff1
REPO=rigaz29/Ascension-R
NEED_GB=9          # Proton, the runtime, the program, and room to build the game's code and shaders

DIR=${XDG_DATA_HOME:-$HOME/.local/share}/ascension-r
KIT= YES= CMD=install
MARK=.ascension-r-linux
APPS=${XDG_DATA_HOME:-$HOME/.local/share}/applications

if [ -t 1 ]; then B=$'\e[1m' Y=$'\e[33m' R=$'\e[31m' N=$'\e[0m'; else B= Y= R= N=; fi
say()  { printf '%s==>%s %s\n' "$B" "$N" "$*"; }
warn() { printf '%sNote:%s %s\n' "$Y" "$N" "$*" >&2; }
die()  { printf '%sStopped:%s %s\n' "$R" "$N" "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }
# ask "question" y|n: the answer's default; with --yes or no terminal, the default is the answer
ask() {
    local a=
    if [ -z "$YES" ] && { : </dev/tty; } 2>/dev/null; then
        if [ "$2" = y ]; then printf '%s [Y/n] ' "$1"; else printf '%s [y/N] ' "$1"; fi
        read -r a </dev/tty || a=
    fi
    case ${a:-$2} in [Yy]*) return 0;; *) return 1;; esac
}

# --- downloads -------------------------------------------------------------------------------------------------------
sha_ok() { [ "$(sha256sum "$1" 2>/dev/null | cut -d' ' -f1)" = "$2" ]; }
# get URL FILE SHA256: goes on where a broken download stopped; the file is there only once its sum is right
get() {
    sha_ok "$2" "$3" && return 0
    local try rc
    for try in 1 2 3; do
        if have curl; then curl -fL --retry 3 --progress-bar -C - -o "$2.part" "$1"
        else wget -c -q --show-progress -O "$2.part" "$1"; fi
        rc=$?
        if sha_ok "$2.part" "$3"; then mv -f "$2.part" "$2"; return 0; fi
        # Whole, or refused to go on (curl 22 and 33, wget 8), and yet another sum: from the start again. An error of
        # the line keeps what there is, for this loop or the next run.
        case $rc in 0|22|33|8) rm -f "$2.part";; esac
        [ "$try" = 3 ] || { warn "the download was not whole, going on"; sleep 2; }
    done
    die "could not download ${1##*/}. Check the connection and run this again."
}

# --- what the PC has -------------------------------------------------------------------------------------------------
check_pc() {
    [ "$(id -u)" != 0 ] || die "run this as yourself, not as root."
    [ "$(uname -m)" = x86_64 ] || die "this needs a 64-bit Intel or AMD PC (this one is $(uname -m))."
    grep -qw avx /proc/cpuinfo || die "the CPU has no AVX, which the port needs."
    grep -qw avx2 /proc/cpuinfo || warn "the CPU has no AVX2: the port runs, somewhat slower."
    have curl || have wget || die "this needs curl or wget: install one with your package manager."
    local t
    for t in tar gzip sha256sum python3; do have $t || die "this needs $t: install it with your package manager."; done
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "this needs Python 3.10 or newer."
    local f gpu=
    for f in /usr/share/vulkan/icd.d/*.json /etc/vulkan/icd.d/*.json /run/opengl-driver/share/vulkan/icd.d/*.json; do
        case $f in *'*'*|*lvp*|*gfxstream*|*virtio*|*dzn*) ;; *) gpu=1;; esac
    done
    if [ -z "$gpu" ] || ! ls /dev/dri/renderD* >/dev/null 2>&1; then
        warn "no Vulkan driver of a graphics card was found. Install your card's (mesa-vulkan-drivers or vulkan-radeon,
      vulkan-intel, or NVIDIA's own driver), or the game will not start or be very slow."
    fi
    local at=$DIR free
    while [ ! -d "$at" ]; do at=$(dirname "$at"); done
    [ -w "$at" ] || die "cannot write to $at."
    free=$(df -Pk "$at" | awk 'NR==2 {print int($4 / 1048576)}')
    if [ ! -e "$DIR/app/Ascension-R.exe" ] && [ "${free:-0}" -lt $NEED_GB ]; then
        die "$at has $free GB free and this needs about $NEED_GB GB. Choose another place with --dir."
    fi
    namespaces || exit 1
}

# Proton's runtime makes itself a container without root; Ubuntu lets only programs with a profile do that.
namespaces() {
    unshare -Ur true 2>/dev/null && return 0
    have bwrap && bwrap --unshare-user --ro-bind / / true 2>/dev/null && return 0
    printf '%sStopped:%s this system does not let programs make user namespaces, which Proton needs.\n' "$R" "$N" >&2
    if [ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null)" = 1 ]; then
        printf '%s\n' "On Ubuntu, allow it for bubblewrap alone, with Ubuntu's own profile, then run this again:" "" \
            "  sudo apt install bubblewrap apparmor-profiles" >&2
        [ -e /etc/apparmor.d/bwrap-userns-restrict ] || printf '%s\n' \
            "  sudo ln -s /usr/share/apparmor/extra-profiles/bwrap-userns-restrict /etc/apparmor.d/" >&2
        printf '%s\n' "  sudo systemctl reload apparmor" >&2
    else
        echo "Your distribution's documentation says how to allow unprivileged user namespaces." >&2
    fi
    return 1
}

# --- the parts -------------------------------------------------------------------------------------------------------
own_folder() {
    if [ -d "$DIR" ] && [ ! -e "$DIR/$MARK" ] && [ -n "$(ls -A "$DIR")" ]; then
        die "$DIR has other files in it. Choose a new folder with --dir."
    fi
    mkdir -p "$DIR/downloads" "$APPS" || die "cannot make $DIR."
    : > "$DIR/$MARK"
}

running() { pgrep -u "$(id -u)" -f 'Ascension-R\.exe' >/dev/null 2>&1; }

get_umu() {
    [ "$(cat "$DIR/umu/version" 2>/dev/null)" = $UMU_VERSION ] && return 0
    say "umu-launcher $UMU_VERSION"
    get "$UMU_URL" "$DIR/downloads/umu.tar" $UMU_SHA256
    rm -rf "$DIR/umu.new"; mkdir "$DIR/umu.new"
    tar -xf "$DIR/downloads/umu.tar" -C "$DIR/umu.new" --strip-components=1 || die "could not unpack umu-launcher."
    [ -f "$DIR/umu.new/umu-run" ] || die "umu-launcher's archive is not as expected."
    echo $UMU_VERSION > "$DIR/umu.new/version"
    rm -rf "$DIR/umu"; mv "$DIR/umu.new" "$DIR/umu"
}

get_proton() {
    if [ ! -f "$DIR/proton/$PROTON/toolmanifest.vdf" ]; then
        say "$PROTON (600 MB)"
        get "$PROTON_URL" "$DIR/downloads/proton.tar.gz" $PROTON_SHA256
        say "Unpacking Proton"
        rm -rf "$DIR/proton.new"; mkdir "$DIR/proton.new"
        tar -xzf "$DIR/downloads/proton.tar.gz" -C "$DIR/proton.new" || die "could not unpack Proton. Is the disk full?"
        [ -f "$DIR/proton.new/$PROTON/toolmanifest.vdf" ] || die "Proton's archive is not as expected."
        rm -rf "$DIR/proton"; mv "$DIR/proton.new" "$DIR/proton"      # an older one goes with it
    fi
    rm -f "$DIR/downloads/proton.tar.gz" "$DIR/downloads/umu.tar"
}

# The name, address and SHA-256 of the latest release's Kit
latest_kit() {
    local json=$DIR/downloads/release.json api=https://api.github.com/repos/$REPO/releases/latest
    if have curl; then curl -fsSL --retry 3 -o "$json" $api; else wget -q -O "$json" $api; fi || return 1
    python3 -I - "$json" <<'PY'
import json, re, sys
for a in json.load(open(sys.argv[1], encoding="utf-8"))["assets"]:
    if re.fullmatch(r"Ascension-R-[\w.-]+-kit-win64\.zip", a["name"]) and re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or ""):
        print(a["name"], a["browser_download_url"], a["digest"][7:])
        sys.exit(0)
sys.exit(1)
PY
}

get_app() {
    if [ -z "$KIT" ]; then
        # The launcher's own Update button keeps it up to date.
        [ -f "$DIR/app/Ascension-R.exe" ] && return 0
        local rel name url sum
        rel=$(latest_kit) || die "could not ask GitHub for the latest release. Try again later, or give the zip with --kit."
        read -r name url sum <<<"$rel"
        say "${name%-kit-win64.zip} (about 160 MB)"
        get "$url" "$DIR/downloads/$name" "$sum"
        KIT=$DIR/downloads/$name
    fi
    [ -f "$KIT" ] || die "there is no $KIT."
    running && die "Ascension-R is running: close it first."
    say "Unpacking Ascension-R"
    rm -rf "$DIR/app.new"
    python3 -I - "$KIT" "$DIR/app.new" <<'PY' || die "could not unpack $KIT."
import os, shutil, sys, zipfile
src, out = sys.argv[1:]
with zipfile.ZipFile(src) as z:
    names = [i for i in z.infolist() if not i.is_dir()]
    top = {i.filename.split("/")[0] for i in names}
    if len(top) != 1:
        sys.exit("not an Ascension-R Kit zip")
    top = top.pop() + "/"
    if top + "Ascension-R.exe" not in z.namelist():
        sys.exit("no Ascension-R.exe in it")
    for i in names:
        parts = i.filename[len(top):].split("/")
        if ".." in parts or "" in parts or "\\" in i.filename:
            sys.exit("a file name that leads out of the folder")
        to = os.path.join(out, *parts)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        with z.open(i) as a, open(to, "wb") as b:
            shutil.copyfileobj(a, b, 1 << 20)
PY
    # Settings, saves and what is made from the game stay beside the program, not in Proton's Windows folder.
    : > "$DIR/app.new/portable.txt"
    mkdir -p "$DIR/app"
    cp -a "$DIR/app.new/." "$DIR/app/" || die "could not copy the program. Is the disk full?"
    rm -rf "$DIR/app.new"
    rm -f "$DIR/downloads/"Ascension-R-*.zip "$DIR/downloads/release.json"
}

write_start() {
    {
        echo '#!/usr/bin/env bash'
        echo '# Starts Ascension-R with Proton (made by Ascension-R-linux.sh). Its output goes to last-run.log here.'
        printf 'D=%q\n' "$DIR"
        printf 'PROTON=%q\n' "$PROTON"
        cat <<'S'
export WINEPREFIX=$D/prefix PROTONPATH=$D/proton/$PROTON GAMEID=umu-default STORE=none
# From Steam, its own libraries are ahead of the system's: Python is not to take them.
if [ -n "${SYSTEM_LD_LIBRARY_PATH-}" ]; then export LD_LIBRARY_PATH=$SYSTEM_LD_LIBRARY_PATH; else unset LD_LIBRARY_PATH; fi
unset PYTHONHOME PYTHONPATH
cd "$D/app" || exit 1
exec python3 "$D/umu/umu-run" "$D/app/Ascension-R.exe" "$@" > "$D/last-run.log" 2>&1
S
    } > "$DIR/start.sh"
    chmod +x "$DIR/start.sh"
    local q=$DIR/start.sh                     # the Exec key's own quoting
    q=${q//\\/\\\\\\\\}; q=${q//\"/\\\\\"}; q=${q//\$/\\\\\$}; q=${q//\`/\\\\\`}; q=${q//%/%%}
    cat > "$APPS/ascension-r.desktop" <<D
[Desktop Entry]
Type=Application
Name=Ascension-R
Comment=God of War: Ascension, from your own copy of the game
Exec="$q"
Icon=$DIR/app/linux/icon.png
Terminal=false
Categories=Game;
StartupWMClass=ascension-r.exe
D
    if have update-desktop-database; then update-desktop-database "$APPS" >/dev/null 2>&1; fi
}

make_prefix() {
    [ -f "$DIR/prefix/ready-$PROTON" ] && return 0
    say "Setting Proton up (the first time downloads the Steam Runtime, about 200 MB)"
    if ! ( unset LD_LIBRARY_PATH PYTHONHOME PYTHONPATH
           export WINEPREFIX=$DIR/prefix PROTONPATH=$DIR/proton/$PROTON GAMEID=umu-default STORE=none
           timeout 1200 python3 "$DIR/umu/umu-run" cmd.exe /c exit 0 ) > "$DIR/setup.log" 2>&1; then
        tail -n 15 "$DIR/setup.log" >&2
        die "Proton did not start. The whole log is $DIR/setup.log."
    fi
    rm -f "$DIR/prefix/ready-"*
    : > "$DIR/prefix/ready-$PROTON"
}

# --- commands --------------------------------------------------------------------------------------------------------
installed() { [ -x "$DIR/start.sh" ] && [ -f "$DIR/app/Ascension-R.exe" ] || die "it is not set up in $DIR: run this with no command first."; }

to_steam() {
    installed
    have steam || die "there is no steam command here (Steam from Flatpak cannot start programs outside it)."
    local url
    url=steam://addnonsteamgame/$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$APPS/ascension-r.desktop")
    touch /tmp/addnonsteamgamefile            # Steam takes the request only with this file there
    if have xdg-open; then xdg-open "$url" >/dev/null 2>&1; else (steam "$url" >/dev/null 2>&1 &); fi
    say "Asked Steam to add Ascension-R: it is in the Library under Non-Steam."
    echo "    Do not choose a compatibility tool for it in Steam: it brings its own Proton."
}

start() {
    installed
    say "Starting Ascension-R (its output: $DIR/last-run.log)"
    "$DIR/start.sh"
}

install() {
    check_pc
    own_folder
    get_umu
    get_proton
    get_app
    write_start
    make_prefix
    say "Ascension-R is set up in $DIR, with an entry in the applications menu."
    cat <<T

    Have your own copy of the game ready, at version 1.12: the folder of an RPCS3 install, or a decrypted dump of the
    disc with its updates installed in RPCS3. The launcher's System tab finds it (Auto detect) or takes its folder
    (Browse; your files are under Z:), then decrypts it and builds the game's code, which takes a while once.
    Only the game's folder and RPCS3's are read. Your saves are in $DIR/app.

T
    if have steam && [ -z "$YES" ] && ask "Add it to Steam too (for the Steam Deck's Gaming Mode)?" n; then to_steam; fi
    if [ -z "$YES" ] && ask "Start it now?" y; then start; fi
}

uninstall() {
    [ -e "$DIR/$MARK" ] || die "it is not set up in $DIR."
    running && die "Ascension-R is running: close it first."
    # A game put in here by hand is not ours to delete.
    local game
    game=$(find "$DIR" -type d -name USRDIR -not -path "$DIR/prefix/*" -print -quit)
    [ -z "$game" ] || die "a game is in there ($(dirname "$game")): move it out first."
    local keep f
    keep=$HOME/Ascension-R-kept-$(date +%Y%m%d-%H%M%S)
    echo "This removes $DIR and the menu entry."
    echo "Your saves, settings, mods and screenshots go to $keep."
    [ -n "$YES" ] || ask "Go on?" n || exit 0
    for f in gamedata/dev_hdd0/home save-backups ascension-r.ini mods screenshots; do
        [ -e "$DIR/app/$f" ] || continue
        mkdir -p "$keep/$(dirname "$f")" && mv "$DIR/app/$f" "$keep/$f" || die "could not keep $f: nothing was removed."
    done
    rm -rf -- "${DIR:?}"
    rm -f "$APPS/ascension-r.desktop"
    say "Removed."
    [ ! -d "$keep" ] || echo "    Kept: $keep"
    echo "    The Steam Runtime stays in ~/.local/share/umu: other programs may use it. If none does, delete that folder."
}

main() {
    while [ $# -gt 0 ]; do
        case $1 in
            install|start|steam|uninstall) CMD=$1;;
            --dir) [ $# -gt 1 ] || die "--dir needs a folder."; DIR=$(realpath -m -- "$2"); shift;;
            --kit) [ $# -gt 1 ] || die "--kit needs a file."; KIT=$(realpath -m -- "$2"); shift;;
            --yes|-y) YES=1;;
            -h|--help) sed -n '2,/^set -u/{/^set -u/d;s/^# \{0,1\}//;p}' "$0"; exit 0;;
            *) die "unknown: $1 (--help lists what there is).";;
        esac
        shift
    done
    case $DIR in /|"$HOME"|"$HOME/") die "choose a folder of its own for --dir.";; esac
    case $CMD in install) install;; start) start;; steam) to_steam;; uninstall) uninstall;; esac
}
main "$@"
