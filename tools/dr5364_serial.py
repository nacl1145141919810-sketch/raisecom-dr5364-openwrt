#!/usr/bin/env python3
"""DR5364 UART console helper for Windows (CH341/CH340 USB-TTL).

Usage:
  python _dr5364_serial.py --list
  python _dr5364_serial.py                 # auto-detect CH341 (VID 1A86)
  python _dr5364_serial.py --port COM5
  python _dr5364_serial.py --port COM5 --log _scratch/dr5364_uart.log

Serial settings: 115200 8N1, no flow control.
Keys: Ctrl+] exits. Enter sends CR. Ctrl+C is forwarded to the router.
Log is written as raw bytes so nothing received is lost.
"""
import argparse
import datetime
import os
import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("pyserial is missing: pip install pyserial")

BAUD = 115200
EXIT_KEY = "\x1d"  # Ctrl+]


def list_all():
    ports = list(list_ports.comports())
    if not ports:
        print("No serial ports found.")
        return
    for p in ports:
        vidpid = ""
        if p.vid is not None:
            vidpid = f"VID:PID={p.vid:04X}:{p.pid:04X}"
        marker = "  <-- CH341/CH340" if p.vid == 0x1A86 else ""
        print(f"{p.device:8s} {p.description}  [{vidpid}] {p.hwid}{marker}")


def find_ch341():
    for p in list_ports.comports():
        if p.vid == 0x1A86:
            return p.device, p.description
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="COM port, e.g. COM5")
    ap.add_argument("--log", help="log file path (raw bytes)")
    ap.add_argument("--list", action="store_true", help="list ports and exit")
    ap.add_argument("--baud", type=int, default=BAUD)
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    if args.list:
        list_all()
        return

    if args.port:
        port = args.port
        desc = ""
    else:
        port, desc = find_ch341()
        if not port:
            print("No CH341/CH340 device found (VID 1A86). Plug it in and check the WCH driver.")
            print("Available ports:")
            list_all()
            sys.exit(2)

    if not args.log:
        os.makedirs("_scratch", exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        args.log = os.path.join("_scratch", f"dr5364-uart-{stamp}.log")
    log_dir = os.path.dirname(os.path.abspath(args.log))
    os.makedirs(log_dir, exist_ok=True)

    try:
        ser = serial.Serial()
        ser.port = port
        ser.baudrate = args.baud
        ser.bytesize = serial.EIGHTBITS
        ser.parity = serial.PARITY_NONE
        ser.stopbits = serial.STOPBITS_ONE
        ser.timeout = 0.05
        ser.xonxoff = False
        ser.rtscts = False
        ser.dsrdtr = False
        ser.open()
        try:
            ser.dtr = False
            ser.rts = False
        except Exception:
            pass
    except Exception as e:
        sys.exit(f"Open {port} failed: {e}")

    print(f"DR5364 UART | {port} {desc} | {args.baud} 8N1")
    print(f"Log: {os.path.abspath(args.log)}")
    print("Power-cycle the router now, press Enter repeatedly to stop U-Boot.")
    print("Ctrl+] exits. Input is sent to the router as typed.")

    is_windows = os.name == "nt"
    if is_windows:
        import msvcrt
    else:
        import select
        import termios
        import tty

    old_term = None
    if not is_windows and sys.stdin.isatty():
        fd = sys.stdin.fileno()
        old_term = termios.tcgetattr(fd)
        tty.setcbreak(fd)

    try:
        with open(args.log, "wb", buffering=0) as logf:
            while True:
                n = ser.in_waiting
                if n:
                    data = ser.read(n)
                    logf.write(data)
                    sys.stdout.write(data.decode("utf-8", errors="replace"))
                    sys.stdout.flush()
                else:
                    time.sleep(0.01)

                # keyboard -> serial
                buf = b""
                if is_windows:
                    while msvcrt.kbhit():
                        ch = msvcrt.getwch()
                        if ch == EXIT_KEY:
                            return
                        if ch in ("\x00", "\xe0"):  # function/arrow prefix
                            msvcrt.getwch()
                            continue
                        if ch == "\r":
                            buf += b"\r"
                        elif ch == "\x08":
                            buf += b"\x08"
                        elif ch == "\x03":
                            buf += b"\x03"
                        else:
                            buf += ch.encode("utf-8", errors="ignore")
                else:
                    r, _, _ = select.select([sys.stdin], [], [], 0)
                    if r:
                        ch = sys.stdin.read(1)
                        if ch == EXIT_KEY:
                            return
                        buf += ch.encode("utf-8", errors="ignore")

                if buf:
                    ser.write(buf)
    except KeyboardInterrupt:
        pass
    finally:
        if old_term is not None:
            try:
                termios.tcsetattr(fd, termios.TCSADRAIN, old_term)
            except Exception:
                pass
        ser.close()
        print("\nSerial closed.")


if __name__ == "__main__":
    main()
