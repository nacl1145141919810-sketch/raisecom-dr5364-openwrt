#!/usr/bin/env python3
"""Upload a file to U-Boot RAM in 128 KiB xmdm segments (XMODEM-CRC, 128B blocks).

U-Boot's ECNT xmdm stops responding after ~240 KiB / ~27 s on this board.
Splitting into short segments keeps every xmdm call well below that limit.
Each segment is sent to a consecutive RAM address; after all segments the
whole image sits contiguously in RAM, ready for `flash <dst> <src> <len> 0`.

Usage:
  python _xmodem_upload_chunks.py --port COM24 --file image.bin --addr 0x82000000
"""
import argparse
import sys
import time

import serial

SOH = 0x01
ACK = 0x06
NAK = 0x15
CAN = 0x18
SUB = 0x1A
CRC_REQ = ord("C")


def crc16_xmodem(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = (((crc << 1) ^ 0x1021) if (crc & 0x8000) else (crc << 1)) & 0xFFFF
    return crc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM24")
    ap.add_argument("--file", required=True)
    ap.add_argument("--addr", default="0x82000000")
    ap.add_argument("--segment", type=lambda s: int(s, 0), default=0x20000)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--retries", type=int, default=20)
    args = ap.parse_args()

    data = open(args.file, "rb").read()
    total = len(data)
    base = int(args.addr, 0)
    seg_max = args.segment
    print(f"file={args.file} bytes={total} base=0x{base:08x} segment=0x{seg_max:x}", flush=True)

    ser = serial.Serial()
    ser.port = args.port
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

    def read_some(seconds):
        t0 = time.time()
        out = b""
        while time.time() - t0 < seconds:
            n = ser.in_waiting
            if n:
                out += ser.read(n)
            else:
                time.sleep(0.002)
        return out

    # make sure we are at the prompt
    ser.write(b"\r")
    read_some(0.3)

    seg_index = 0
    off = 0
    while off < total:
        seg = data[off:off + seg_max]
        seg_len = len(seg)
        seg_addr = base + off
        seg_index += 1

        ser.reset_input_buffer()
        cmd = f"xmdm {seg_addr:x} {seg_len:x}\r".encode()
        ser.write(cmd)
        # wait for receiver's 'C'
        t0 = time.time()
        got_c = False
        boot_txt = b""
        while time.time() - t0 < 10:
            n = ser.in_waiting
            if n:
                ch = ser.read(n)
                boot_txt += ch
                if CRC_REQ in ch:
                    got_c = True
                    break
            else:
                time.sleep(0.002)
        if not got_c:
            print(f"\nseg {seg_index}: no 'C' from U-Boot. Output: {boot_txt[-200:]!r}")
            sys.exit(1)

        i = 0
        block = 1
        t_seg = time.time()
        failed = False
        while i < seg_len:
            part = seg[i:i + 128]
            if len(part) < 128:
                part += bytes([SUB]) * (128 - len(part))
            pkt = bytes([SOH, block & 0xFF, 0xFF - (block & 0xFF)]) + part + \
                crc16_xmodem(part).to_bytes(2, "big")
            ok = False
            for attempt in range(args.retries):
                ser.reset_input_buffer()
                ser.write(pkt)
                deadline = time.time() + 1.2
                ack = None
                while time.time() < deadline:
                    n = ser.in_waiting
                    if n:
                        ch = ser.read(n)
                        for b in ch:
                            if b in (ACK, NAK, CAN):
                                ack = b
                                break
                        if ack is not None:
                            break
                    else:
                        time.sleep(0.001)
                if ack == ACK:
                    ok = True
                    break
                if ack == CAN:
                    print(f"\nseg {seg_index}: receiver CAN at {off + i}")
                    sys.exit(2)
                time.sleep(0.05)
            if not ok:
                print(f"\nseg {seg_index}: failed at file offset {off + i} after {args.retries} retries")
                failed = True
                break
            i += 128
            block = (block + 1) & 0xFF
        if failed:
            sys.exit(3)

        # EOT -> xmdm prints received len=... and returns to bldr>
        eot_acked = False
        for _ in range(10):
            ser.reset_input_buffer()
            ser.write(bytes([4]))
            deadline = time.time() + 0.6
            while time.time() < deadline:
                n = ser.in_waiting
                if n:
                    ch = ser.read(n)
                    if ACK in ch:
                        eot_acked = True
                        break
                    if NAK in ch:
                        break
                else:
                    time.sleep(0.002)
            if eot_acked:
                break
            time.sleep(0.05)
        tail = read_some(0.6)
        if not eot_acked:
            print(f"\nseg {seg_index}: EOT not acknowledged; tail={tail[-120:]!r}")
            sys.exit(4)
        elapsed = time.time() - t_seg
        print(f"\rseg {seg_index:3d}: 0x{seg_addr:08x} len=0x{seg_len:x} ok ({elapsed:.1f}s)  [{off+seg_len}/{total}]", flush=True)
        if b"bldr>" not in tail:
            # give it a bit more time to print the prompt
            more = read_some(0.4)
            tail += more
            if b"bldr>" not in tail:
                print(f"  note: prompt not seen after seg {seg_index}; tail={tail[-120:]!r}")
        off += seg_len

    print(f"\nALL SEGMENTS SENT: {total} bytes at 0x{base:08x}", flush=True)
    ser.close()


if __name__ == "__main__":
    main()
