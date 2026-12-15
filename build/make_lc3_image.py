#!/usr/bin/env python3
"""Rebuild the DR5364 initramfs TRX with LZMA properties 0x5d (lc=3,lp=0,pb=2).

U-Boot's LZMA decoder on this EN7528 rejects streams with props 0x6d
(-lc1 -lp2 -pb2) and accepts the stock 0x5d stream. The OpenWrt build's `lzma`
step produced 0x6d, so rebuild the outer compression manually with the default
LZMA 4.65 settings and wrap it with econet's tclinux-trx.sh.
"""
import os
import struct
import subprocess

BUILD = "/home/build/openwrt"
LINUX = BUILD + "/build_dir/target-mipsel_24kc_musl/linux-econet_en7528"
LZMA = BUILD + "/staging_dir/host/bin/lzma"
TRXDIR = BUILD + "/target/linux/econet/image"

kernel = open(LINUX + "/vmlinuz.bin-initramfs", "rb").read()
dtb = open(LINUX + "/image-en7528_raisecom_dr5364.dtb", "rb").read()
jump = b"\x00\x80\x00\x08" + b"\x00" * 122876
raw = jump + kernel + dtb
open("/tmp/payload.raw", "wb").write(raw)
print("payload bytes", len(raw), "kernel", len(kernel), "dtb", len(dtb))

subprocess.run([LZMA, "e", "/tmp/payload.raw", "/tmp/payload.lzma"], check=True)
lz = open("/tmp/payload.lzma", "rb").read()
print("lzma bytes", len(lz), "head", lz[:13].hex(), "props", lz[0])

out = "/tmp/initramfs-lc3.trx"
with open(out, "wb") as fo:
    r = subprocess.run(
        ["./tclinux-trx.sh", "--kernel", "/tmp/payload.lzma",
         "--version", "OpenWrt-r0-14d187f", "--endian", "le",
         "--loadaddr", "0x80002000"],
        cwd=TRXDIR, stdout=fo, stderr=subprocess.PIPE)
print("trx exit", r.returncode, r.stderr.decode("utf-8", "replace").strip())
if r.returncode != 0:
    raise SystemExit(r.returncode)
d = open(out, "rb").read()
hdrlen, totlen = struct.unpack_from("<II", d, 4)
kl, rl, rf = struct.unpack_from("<III", d, 0x50)
print("trx size", len(d), "magic", d[:4], "hdrlen", hex(hdrlen),
      "totlen", hex(totlen), "kernlen", hex(kl), "rootfs", rl,
      "loadaddr", hex(struct.unpack_from("<I", d, 0x7c)[0]))
raw2 = __import__("lzma").decompress(d[0x100:0x100 + kl])
print("decompressed", len(raw2), "jump", raw2[:4].hex(),
      "dtb?", raw2.find(b"Raisecom DR5364") >= 0)
