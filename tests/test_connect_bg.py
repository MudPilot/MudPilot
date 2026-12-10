"""(12-10) Clicking Connect never freezes the window: the socket opens on a thread (Omniverse was down, the connect
timed out after 15 s and the window hung that long). The session takes the socket on the window's thread."""
import os, sys, socket, queue, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config, app as appmod

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

errs = []
appmod.messagebox.showerror = lambda *a, **k: errs.append(a[-1])
class FakeSess:
    def __init__(self):
        self.settings = config.Settings(); self.settings.save = lambda: None
        self.password = None; self._bg = queue.Queue(); self.logs = []; self.conns = []
        class T: connected = False
        self.telnet = T()
    def log(self, m): self.logs.append(m)
    def connect(self, h, p, sock=None):
        if not h: raise ValueError("No host set")
        self.conns.append((h, p, sock)); self.telnet.connected = True
    def _retry_delay(self): return 60
class Me:
    def __init__(self): self.s = FakeSess(); self._connecting = None
    def add_log(self, m): pass
    _connect_done = appmod.App._connect_done
def pump(me, secs=5):
    end = time.time() + secs
    while time.time() < end:
        while not me.s._bg.empty():
            me.s._bg.get_nowait()()
        if me._connecting is None: return
        time.sleep(0.02)

srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1); port = srv.getsockname()[1]
me = Me()
t0 = time.time()
appmod.App._do_connect(me, "127.0.0.1", port, "u", "", False)
check(f"returns at once ({time.time() - t0:.2f} s), nothing connected yet", time.time() - t0 < 0.5 and not me.s.conns)
appmod.App._do_connect(me, "127.0.0.1", port, "u", "", False)
pump(me)
check(f"then the session gets the socket, once ({len(me.s.conns)})", len(me.s.conns) == 1 and me.s.conns[0][2] is not None)
me.s.conns[0][2].close()

free = socket.socket(); free.bind(("127.0.0.1", 0)); dead = free.getsockname()[1]; free.close()
me = Me(); errs.clear()
appmod.App._do_connect(me, "127.0.0.1", dead, "u", "", False)
pump(me)
check(f"refused: message shown, not connected ({errs})", errs and not me.s.conns)
me = Me(); errs.clear(); me.s.settings.auto_reconnect = True
appmod.App._do_connect(me, "127.0.0.1", dead, "u", "", False, auto=True)
pump(me)
check("opening by itself: no box, keeps trying", not errs and me.s._want_connected and any("trying again" in l for l in me.s.logs))
srv.close()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
