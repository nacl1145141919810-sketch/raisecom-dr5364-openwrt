#!/usr/bin/env python3
"""From the running OpenWrt shell: reboot and hammer CR to stop U-Boot."""
import sys
import time
import serial

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM24"
LOG = sys.argv[2] if len(sys.argv) > 2 else "_scratch/reboot_to_uboot.bin"

ser = serial.Serial(PORT, 115200, timeout=0.05)
ser.dtr = False
ser.rts = False
ser.write(b"\r")
time.sleep(0.2)
ser.reset_input_buffer()
ser.write(b"reboot\r")
t0 = time.time()
last_cr = 0.0
buf = b""
with open(LOG, "wb") as f:
    while time.time() - t0 < 35:
        if time.time() - last_cr > 0.25:
            ser.write(b"\r")
            last_cr = time.time()
        n = ser.in_waiting
        if n:
            ch = ser.read(n)
            buf += ch
            f.write(ch)
            f.flush()
            sys.stdout.write(ch.decode("utf-8", "replace"))
            sys.stdout.flush()
            if b"UserName" in buf[-400:] or b"Password" in buf[-400:]:
                print("\n[STOPPED] U-Boot login prompt seen", flush=True)
                break
        else:
            time.sleep(0.005)
ser.close()
print("\n[END]", flush=True)
