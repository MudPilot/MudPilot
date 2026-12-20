"""Tracebacks hunt 2026-12-20: Scheduled actions → 'relog' only logged off (it called s.relog() if there was one —
there wasn't — else disconnect(), which also turned auto-reconnect's 'want connected' off). '@relog' and a
Scheduled 'log on' connected on the window's thread: a server that's down froze the window up to 15 s and the
refused line raised out of the loop; no host set raised ValueError; '@relog' in a practice session went to the real
server instead of back to the one it was on. Now: relog() exists; reconnecting opens the socket on a thread and goes
back to the last server (log on: the one in Settings)."""
import os, sys, time, socket, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("PORT", 21600))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", PORT)); srv.listen(5)
got = []
def accept():
    while True:
        try:
            c, _a = srv.accept()
        except OSError:
            return
        got.append(c)
threading.Thread(target=accept, daemon=True).start()

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.host = ""
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(str(m))

def poll_until(cond, secs=5):
    t = time.time()
    while time.time() - t < secs:
        s.poll()
        if cond():
            return True
        time.sleep(0.05)
    return False

# connected to the practice server (here: our listener), no host in Settings
s.practice = True
s.connect("127.0.0.1", PORT)
check("connected", s.telnet.connected and poll_until(lambda: len(got) == 1))

# 1. Scheduled 'relog': logs off, and back on ~8 s later
st.schedules = [{"every": 0.0001, "action": "relog", "on": True}]
s.scheduler.tick(); s.scheduler._fired[0] -= 10
s.scheduler.tick()
st.schedules = []
check("scheduled relog hung up", not s.telnet.connected)
check(f"…and a log-on is due ({s.remote._relog_at:.0f})", s.remote._relog_at > time.time())

# 2. the relog's log-on: no ValueError with no host, back to the server it was on, the window never waits
s.remote._relog_at = time.time() - 1
real = socket.create_connection
def slow(*a, **k):
    time.sleep(1.0)
    return real(*a, **k)
socket.create_connection = slow
t0 = time.time()
err = None
try:
    s.remote.tick()
except Exception as ex:
    err = ex
took = time.time() - t0
check(f"relog's log-on raised nothing ({err!r})", err is None)
check(f"…and didn't hold the window ({took:.2f} s)", took < 2.0)   # (a blocking connect holds it up to 15 s; 2 s leaves room for a busy test machine)
check("back on, to the same (practice) server", poll_until(lambda: s.telnet.connected and len(got) == 2))
check("…still a practice session", s.practice)
socket.create_connection = real

# 3. Scheduled 'log on' with the server down: logged, nothing raised
s.disconnect()
st.host, st.port = "127.0.0.1", PORT + 1          # nothing listens there
st.schedules = [{"every": 0.0001, "action": "log on", "on": True}]
s.scheduler._fired = {}
s.scheduler.tick(); s.scheduler._fired[0] -= 10
err = None
try:
    s.scheduler.tick()
except Exception as ex:
    err = ex
st.schedules = []
check(f"log on with the server down raised nothing ({err!r})", err is None)
check("…and says it failed", poll_until(lambda: any("Scheduled log on failed" in l for l in logs)))
check("…the real game's server, not practice", not s.practice)

# 4. no host anywhere: said, not raised
s2 = Session(config.Settings(), world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s2._no_log_file = True
s2.settings.save = lambda: None; s2.settings.host = ""
l2 = []
s2.log = lambda m, *a, **k: l2.append(str(m))
s2.remote._relog_at = time.time() - 1
err = None
try:
    s2.remote.tick()
except Exception as ex:
    err = ex
check(f"@relog with no host: no ValueError ({err!r})", err is None and any("no host" in l for l in l2))

srv.close()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
