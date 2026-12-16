# Simulates other apps: allocates and touches N GiB of RAM, holds it until killed.
import sys, time
n = int(float(sys.argv[1]) * 2**30)
buf = bytearray(n)
for i in range(0, n, 4096): buf[i] = 1
print("HOG holding", sys.argv[1], "GiB", flush=True)
while True: time.sleep(60)
