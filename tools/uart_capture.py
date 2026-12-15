#!/usr/bin/env python3
"""Pure UART listener: capture everything for N seconds, send nothing."""
import argparse
import os
import sys
import time

import serial


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM24")
    ap.add_argument("--seconds", type=float, default=90)
    ap.add_argument("--log", required=True)
    args = ap.parse_args()

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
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

    print(f"LISTEN {args.port} 115200 log={os.path.abspath(args.log)} for {args.seconds}s", flush=True)
    t0 = time.time()
    total = 0
    with open(args.log, "wb", buffering=0) as f:
        while time.time() - t0 < args.seconds:
            n = ser.in_waiting
            if n:
                data = ser.read(n)
                total += len(data)
                f.write(data)
                sys.stdout.write(data.decode("utf-8", errors="replace"))
                sys.stdout.flush()
            else:
                time.sleep(0.02)
    ser.close()
    print(f"\nLISTEN_DONE bytes={total}", flush=True)


if __name__ == "__main__":
    main()
