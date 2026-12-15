#!/usr/bin/env python3
"""Capture DR5364 boot log and try to break into U-Boot.

Sends CR every 0.35s while there is no sign of the U-Boot prompt/login, then
stops sending so a password prompt is not filled with empty lines.
Logs raw bytes to _scratch and prints decoded text to stdout.
"""
import argparse
import datetime
import os
import sys
import time

import serial

STOP_PATTERNS = [b"Password", b"password", b"U-Boot>", b"u-boot>", b"\n=> ", b"\r\n=> ", b"\r=> ", b"\n# ", b"uboot>"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM24")
    ap.add_argument("--seconds", type=float, default=120)
    ap.add_argument("--interval", type=float, default=0.35)
    ap.add_argument("--log", default=None)
    args = ap.parse_args()

    os.makedirs("_scratch", exist_ok=True)
    if not args.log:
        args.log = os.path.join("_scratch", "dr5364-boot-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + ".bin")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    ser = serial.Serial()
    ser.port = args.port
    ser.baudrate = 115200
    ser.bytesize = serial.EIGHTBITS
    ser.parity = serial.PARITY_NONE
    ser.stopbits = serial.STOPBITS_ONE
    ser.timeout = 0.05
    ser.xonxoff = False
    ser.rtscts = False
    ser.dsrdtr = False
    try:
        ser.open()
        try:
            ser.dtr = False
            ser.rts = False
        except Exception:
            pass
    except Exception as e:
        sys.exit(f"OPEN FAILED: {e}")

    print(f"CAPTURE {args.port} 115200 8N1 log={os.path.abspath(args.log)}", flush=True)
    print("Power-cycle the router now (12V unplug -> plug). Waiting for U-Boot...", flush=True)

    start = time.time()
    last_send = 0.0
    buf = b""
    stopping = False
    while time.time() - start < args.seconds:
        if not stopping and time.time() - last_send >= args.interval:
            try:
                ser.write(b"\r")
            except Exception as e:
                print(f"WRITE FAILED: {e}", flush=True)
                break
            last_send = time.time()
        n = ser.in_waiting
        if n:
            data = ser.read(n)
            buf += data
            with open(args.log, "ab") as f:
                f.write(data)
            sys.stdout.write(data.decode("utf-8", errors="replace"))
            sys.stdout.flush()
            if not stopping:
                for pat in STOP_PATTERNS:
                    if pat in buf:
                        stopping = True
                        print("\n[CAPTURE] prompt/password detected; CR auto-send stopped.", flush=True)
                        break
        else:
            time.sleep(0.01)

    ser.close()
    print("\n[CAPTURE] done.", flush=True)


if __name__ == "__main__":
    main()
