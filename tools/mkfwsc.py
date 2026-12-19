#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# The firmware as an FM-1 update package (.fwsc) for FM-1 emulators (fm1-emu, the RemoteFM1 site's emulator), which
# load .fwsc but not the plain area. Not for a real FM-1: install that with the installer page or the .area.
#   tools/mkfwsc.py build/fw/fw.area OUT.fwsc
# The package (JieLi UFW/JLFS, as the emulators read it): 20 blocks of 0x2F header bytes, each followed by one byte of
# the product name (FM-1_EMU); one entry, the flash image, right after the header. The image: the JLFS root head, an
# all-zero isd_config.ini (chip key 0xFFFF), and the application area at 0x4000, scrambled with that key. Written for
# this project; it rebuilds the SLOOP 3.4.1 emulator package byte for byte from sloop3-3.4.1.area.
import struct
import sys

PRODUCT = "FM-1_EMU"
AREA_AT = 0x4000
KEY = 0xFFFF                                            # what an all-zero isd_config.ini decodes to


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


def flash_image(area):
    img = bytearray(b"\xFF" * (AREA_AT + len(area)))
    img[0:32] = head(0, len(img), 0x81, 0, "flash")
    img[32:64] = head(0x100, 34, 0x82, 0, "isd_config.ini")
    img[64:96] = head(AREA_AT, len(area), 0x81, 1, "app_dir_head")
    img[0x100:0x122] = bytes(34)                        # the blob and its CRC: zero
    img[AREA_AT:] = area
    for q in range(0, len(area), 32):                   # each 32 bytes: the key xor (their place in the area / 4)
        mask(img, AREA_AT + q, min(32, len(area) - q), KEY ^ ((q >> 2) & 0xFFFF))
    return img


def package(area):
    img = flash_image(area)
    hdr = bytearray(20 * 0x2F)
    struct.pack_into("<H", hdr, 8, 1)                   # one entry
    struct.pack_into("<H", hdr, 0, crc16(hdr[2:0x40]))
    mask(hdr, 0, 0x40)
    e = bytearray(0x50)
    struct.pack_into("<II", e, 8, len(hdr), len(img))   # type 0 (the flash image): its offset and size
    mask(e, 0, 0x50)
    hdr[0x40:0x90] = e
    out = bytearray()
    for i in range(20):
        out += hdr[i * 0x2F:(i + 1) * 0x2F] + bytes([(ord(PRODUCT[i]) + i + 1) & 0xFF if i < len(PRODUCT) else 0x7D])
    return bytes(out + img)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: tools/mkfwsc.py AREA OUT.fwsc")
    area = open(sys.argv[1], "rb").read()
    if area[16:29] != b"app_area_head":
        sys.exit(f"{sys.argv[1]}: not an application area")
    open(sys.argv[2], "wb").write(package(area))
