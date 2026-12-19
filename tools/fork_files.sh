#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# This fork's ready-to-use files in firmware/, from the last build (fw/build.sh writes build/fw/):
#   firmware/sloop3-fork.area             the application area: m-bootloader, the RemoteFM1 app
#   firmware/sloop3-fork.fwsc             the same firmware as an update package: M-Flasher, FM-1 emulators (tools/mkfwsc.py)
#   firmware/installer-sloop3-fork.html   the installer page, the firmware inside
# The web editor (editor.html) and the user guide (docs/guide.html) are built in place.   tools/fork_files.sh
set -eu
cd "$(dirname "$0")/.."
B=build/fw
for f in $B/fw.area $B/installer-fm1.html; do test -f "$f" || { echo "$f missing: run fw/build.sh first"; exit 1; }; done
test "$B/fw.area" -nt fw/main.c || { echo "$B/fw.area is older than fw/main.c: run fw/build.sh first"; exit 1; }
mkdir -p firmware
cp $B/fw.area firmware/sloop3-fork.area
VER=$(sed -n 's/^#define VERSION "\([^"]*\)".*/\1/p' fw/main.c)
rm -f firmware/sloop3-fork-emulator.fwsc
python3 tools/mkfwsc.py $B/fw.area "$VER" firmware/sloop3-fork.fwsc
cp $B/installer-fm1.html firmware/installer-sloop3-fork.html
cmp -s web/editor.html editor.html || { echo "editor.html differs from web/editor.html: run python3 tools/mkeditor.py and copy it"; exit 1; }
echo "firmware/: SLOOP $VER (fork)"; ls -l firmware
