#!/usr/bin/env python3
"""Build the small DR5364 kernel TRX with LZMA props 0x5d (compatible with the
EN7528 U-Boot) and DTS bootargs root=/dev/mtdblock4.

Also copies root.squashfs to the Windows workspace for upload.
"""
import os
import shutil
import struct
import subprocess

BUILD = "/home/build/openwrt"
LINUX = BUILD + "/build_dir/target-mipsel_24kc_musl/linux-econet_en7528"
LZMA = BUILD + "/staging_dir/host/bin/lzma"
TRXDIR = BUILD + "/target/linux/econet/image"
WINOUT = "/mnt/c/Users/Administrator/OneDrive/文档/deepseek-harness/default-workspace/owrt-dr5364/out"

kernel = open(LINUX + "/vmlinuz.bin", "rb").read()
dtb = open(LINUX + "/image-en7528_raisecom_dr5364.dtb", "rb").read()
print("kernel", len(kernel), "dtb", len(dtb), "dtb bootargs?",
      b"root=/dev/mtdblock4" in dtb, b"console=ttyS0" in dtb)
jump = b"\x00\x80\x00\x08" + b"\x00" * 122876
raw = jump + kernel + dtb
open("/tmp/small_payload.raw", "wb").write(raw)
subprocess.run([LZMA, "e", "/tmp/small_payload.raw", "/tmp/small_payload.lzma"], check=True)
lz = open("/tmp/small_payload.lzma", "rb").read()
print("lzma", len(lz), "head", lz[:13].hex(), "props", lz[0])

out = "/tmp/small-lc3.trx"
with open(out, "wb") as fo:
    r = subprocess.run(
        ["./tclinux-trx.sh", "--kernel", "/tmp/small_payload.lzma",
         "--version", "OpenWrt-r0-14d187f", "--endian", "le",
         "--loadaddr", "0x80002000"],
        cwd=TRXDIR, stdout=fo, stderr=subprocess.PIPE)
print("trx exit", r.returncode, r.stderr.decode("utf-8", "replace").strip())
if r.returncode != 0:
    raise SystemExit(r.returncode)
d = open(out, "rb").read()
kl, rl, rf = struct.unpack_from("<III", d, 0x50)
hdrlen, totlen = struct.unpack_from("<II", d, 4)
print("trx size", len(d), "magic", d[:4], "totlen", hex(totlen),
      "kernlen", hex(kl), "loadaddr", hex(struct.unpack_from("<I", d, 0x7c)[0]))
raw2 = __import__("lzma").decompress(d[0x100:0x100 + kl])
print("decompressed", len(raw2), "dtb-original-path?", raw2.find(b"root=/dev/mtdblock4") >= 0)

os.makedirs(WINOUT, exist_ok=True)
shutil.copyfile(out, WINOUT + "/dr5364-kernel-lc3.trx")
shutil.copyfile(LINUX + "/root.squashfs", WINOUT + "/dr5364-rootfs.squashfs")
print("copied to", WINOUT)
