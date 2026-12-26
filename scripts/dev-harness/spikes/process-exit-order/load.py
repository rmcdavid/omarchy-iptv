#!/usr/bin/env python3
# load.py -- hx26: N busy children for at most SECS, stopped through pidfds
# this process opened for the children it started itself.
#   load.py N SECS STOPFILE     ends when STOPFILE exists or SECS pass
import os, signal, subprocess, sys, time

n, secs, stop = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
kids = []
for _ in range(n):
    p = subprocess.Popen([sys.executable, "-I", "-c", "import time\ne=time.monotonic()+%r\nwhile time.monotonic()<e:\n    pass\n" % (secs + 5.0)])
    kids.append((p, os.pidfd_open(p.pid)))
sys.stderr.write("load.py: %d busy children: %s\n" % (n, " ".join(str(p.pid) for p, _ in kids)))
end = time.monotonic() + secs
while time.monotonic() < end and not os.path.exists(stop):
    time.sleep(0.2)
for p, fd in kids:
    try:
        signal.pidfd_send_signal(fd, signal.SIGTERM)
    except ProcessLookupError:
        pass
for p, fd in kids:
    p.wait()
    os.close(fd)
sys.stderr.write("load.py: stopped\n")
