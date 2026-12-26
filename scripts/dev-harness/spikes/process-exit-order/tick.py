#!/usr/bin/env python3
# tick.py -- hx26: a steady source of events for the probe's witnesses.
#   tick.py stdout - SECS     print "t" and a newline about every 0.3 ms
#   tick.py sock PATH SECS    listen on PATH, print "ready", and send the same to the one peer
#   tick.py file PATH SECS    append one byte to PATH about every 1 ms
# Ends by itself after SECS, or as soon as its reader is gone. Stdlib only.
import os, socket, sys, time

mode, path, secs = sys.argv[1], sys.argv[2], float(sys.argv[3])
end = time.monotonic() + secs
try:
    if mode == "stdout":
        fd = sys.stdout.fileno()
        while time.monotonic() < end:
            os.write(fd, b"t\n")
            time.sleep(0.0003)
    elif mode == "sock":
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(path)
        os.chmod(path, 0o600)
        srv.listen(1)
        srv.settimeout(max(1.0, secs))
        os.write(sys.stdout.fileno(), b"ready\n")
        conn, _ = srv.accept()
        while time.monotonic() < end:
            conn.sendall(b"t\n")
            time.sleep(0.0003)
        conn.close()
        os.unlink(path)
    elif mode == "file":
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        ppid = os.getppid()
        while time.monotonic() < end and os.getppid() == ppid:
            os.write(fd, b"x")
            time.sleep(0.001)
            if os.fstat(fd).st_size > 4096:
                os.ftruncate(fd, 0)
        os.close(fd)
except (BrokenPipeError, ConnectionError, socket.timeout, OSError):
    pass
