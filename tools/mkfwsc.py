#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# The firmware as an FM-1 update package (.fwsc), for M-Flasher (it installs the app area only, from 0x4000, and keeps
# m-bootloader, which SLOOP 3 needs) and for FM-1 emulators (fm1-emu, the RemoteFM1 site's).
#   tools/mkfwsc.py AREA VERSION OUT.fwsc
# The package (JieLi UFW, as M-Flasher's src/formats.rs reads it): a 64-byte header and one 80-byte entry (flash.bin),
# both masked with 0xFFFF, with the identity FM-1_SLOOP<VERSION> woven into the first 20 blocks (byte 0x2F of each
# 0x30, char + i + 1; 0x7D after it). flash.bin, whole 4 KiB sectors: a stand-in boot area (the JLFS root head,
# isd_config.ini holding the chip key 0x980F, app_dir_head; no bootloader, so M-Flasher never writes it), then the
# application area at 0x4000, encrypted with the chip key as the installer page does (web/fwpkg.js encArea).
# Written for this project.
import struct
import sys

AREA_AT, SECTOR, KEY = 0x4000, 0x1000, 0x980F           # the key: every FM-1 seen so far (M-Flasher's CHIP_KEY)


def crc16(d):
    c = 0
    for b in d:
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def mask(buf, off, n, key=0xFFFF):
    for i in range(n):
        buf[off + i] ^= key & 0xFF
        key = ((key << 1) ^ (0x1021 if key & 0x8000 else 0)) & 0xFFFF


def head(offset, size, flags, last, name):
    h = bytearray(32)
    struct.pack_into("<HHIIBBH", h, 0, 0, 0, offset, size, flags, 0, last)
    h[16:16 + len(name)] = name.encode()
    struct.pack_into("<H", h, 0, crc16(h[2:]))
    mask(h, 0, 32)
    return h


def key_blob(key):                                      # 32 bytes isd_config.ini's decoding turns into the key, its CRC
    d = bytearray([0x10] * 16) + bytearray(16)          # (the first 16 sum to 0: the threshold 0x55)
    for i in range(16):
        d[16 + i] = d[15 - i] ^ (0x00 if key >> i & 1 else 0xFF)
    return bytes(d) + struct.pack("<H", crc16(d))


def flash_image(area):
    size = AREA_AT + (len(area) + SECTOR - 1) // SECTOR * SECTOR
    img = bytearray(b"\xFF" * size)
    img[0:32] = head(0, size, 0x81, 0, "flash")
    img[32:64] = head(0x100, 34, 0x82, 0, "isd_config.ini")
    img[64:96] = head(AREA_AT, len(area), 0x81, 1, "app_dir_head")
    img[0x100:0x122] = key_blob(KEY)
    img[AREA_AT:AREA_AT + len(area)] = area
    for q in range(0, len(area), 32):                   # each 32 bytes: the key xor (their place in the area / 4)
        mask(img, AREA_AT + q, min(32, len(area) - q), KEY ^ ((q >> 2) & 0xFFFF))
    return bytes(img)


def package(area, identity):
    if len(identity) > 20 or any((ord(c) + i + 1) & 0xFF == 0x7D for i, c in enumerate(identity)):
        sys.exit(f"identity {identity!r}: at most 20 characters, none encoding to the end marker")
    img = flash_image(area)
    at = 0x400                                          # flash.bin's offset in the image: past the 20 marked blocks
    e = bytearray(0x50)
    struct.pack_into("<HHHHIII", e, 0, 0, 0, crc16(img), 0, at, len(img), len(img))
    e[0x40:0x49] = b"flash.bin"
    mask(e, 0, 0x50)
    hdr = bytearray(0x40)
    struct.pack_into("<HHIH", hdr, 0, 0, crc16(e), at + len(img), 1)
    struct.pack_into("<H", hdr, 0, crc16(hdr[2:]))
    mask(hdr, 0, 0x40)
    logical = bytearray(b"\xFF" * at) + img
    logical[0:0x40] = hdr
    logical[0x40:0x90] = e
    out = bytearray()
    for i in range(20):
        out += logical[i * 0x2F:(i + 1) * 0x2F] + bytes([(ord(identity[i]) + i + 1) & 0xFF if i < len(identity) else 0x7D])
    return bytes(out + logical[20 * 0x2F:])


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: tools/mkfwsc.py AREA VERSION OUT.fwsc")
    area = open(sys.argv[1], "rb").read()
    if area[16:29] != b"app_area_head":
        sys.exit(f"{sys.argv[1]}: not an application area")
    open(sys.argv[3], "wb").write(package(area, "FM-1_SLOOP" + sys.argv[2]))
