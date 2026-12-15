import time, serial
s = serial.Serial("COM24", 115200, timeout=0.1)
s.reset_input_buffer()
s.write(b"\r")
time.sleep(0.3)
s.write(b"memwl bfb00040 80000000\r")
t0 = time.time()
buf = b""
f = open("_scratch/boot_after_softreset.bin", "wb")
while time.time() - t0 < 50:
    d = s.read(4096)
    if d:
        f.write(d); f.flush(); buf += d
f.close(); s.close()
print("captured", len(buf), "bytes")
