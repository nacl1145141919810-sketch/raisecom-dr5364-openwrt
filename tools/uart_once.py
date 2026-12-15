#!/usr/bin/env python3
"""One-shot UART I/O: read current buffer, optionally send text, then read.

Example:
  python _uart_once.py --port COM24 --wait 2
  python _uart_once.py --port COM24 --send "help" --cr --wait 3
  python _uart_once.py --port COM24 --send "nE7jA%5m" --cr --wait 3 --log _scratch/login.bin
"""
import argparse
import os
import sys
import time

import serial


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM24")
    ap.add_argument("--send", default=None, help="text to send (backslash escapes NOT interpreted)")
    ap.add_argument("--cr", action="store_true", help="append CR after send text")
    ap.add_argument("--wait", type=float, default=2.0, help="seconds to read after send")
    ap.add_argument("--pre-read", type=float, default=0.3)
    ap.add_argument("--log", default=None)
    args = ap.parse_args()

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

    def drain(seconds):
        out = b""
        t0 = time.time()
        while time.time() - t0 < seconds:
            n = ser.in_waiting
            if n:
                data = ser.read(n)
                out += data
                sys.stdout.write(data.decode("utf-8", errors="replace"))
                sys.stdout.flush()
            else:
                time.sleep(0.02)
        return out

    all_data = b""
    all_data += drain(args.pre_read)
    if args.send is not None:
        payload = args.send.encode("utf-8", errors="replace")
        if args.cr:
            payload += b"\r"
        ser.write(payload)
        all_data += drain(args.wait)
    else:
        all_data += drain(args.wait)

    if args.log:
        os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
        with open(args.log, "ab") as f:
            f.write(all_data)
    ser.close()


if __name__ == "__main__":
    main()
