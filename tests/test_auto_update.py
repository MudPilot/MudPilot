"""Dan, 2026-12-08: "a setting to auto-update and have it check hourly" — not for everybody (off by default).
remote._auto_update_tick: 5 min after opening, then every hour, look for a new release; download it and take the
@update safe restart (control folder) — but not on a Go to (could be on the way to a boss), not while Hands off is on,
not mid hand-fight. A version you said Skip to is left alone."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, updater, __version__
from mudpilot.session import Session
from types import SimpleNamespace
MPath = lambda title, steps: SimpleNamespace(title=title, steps=steps, is_loop=False)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

newer = ".".join(__version__.split(".")[:-1] + [str(int(__version__.split(".")[-1]) + 1)])
checks = []
updater.under_launcher = lambda: True
updater.frozen = lambda: True
updater.check = lambda: checks.append(1) or {"version": newer, "asset": "x.zip", "notes": "", "url": ""}
updater.download = lambda info, progress=None: "x.zip"

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
tmp = tempfile.mkdtemp()
s.control._p = lambda f: os.path.join(tmp, f)
s.updatesync.announce = lambda v: None
logs = []
s.log = lambda m, *a, **k: logs.append(m)
r = s.remote
req = os.path.join(tmp, "restart.request")

def wait(state_ok, secs=3):
    end = time.time() + secs
    while time.time() < end:
        r._update_tick()
        if state_ok():
            return True
        time.sleep(0.05)
    return False

check("off by default", st.auto_update is False)
r._auto_update_tick()
check("first tick only schedules the first look (5 min after opening)", 290 <= r._auto_next - time.time() <= 300)
r._auto_next = 0; r._auto_update_tick()
check("switched off: never looks", not checks and not getattr(r, "_upd", None))

st.auto_update = True
r._auto_next = 0; r._auto_update_tick()
check("on: looks, and the next look is an hour away", 3590 <= r._auto_next - time.time() <= 3600)
check(f"a newer release gets downloaded and a safe restart asked for", wait(lambda: os.path.exists(req)))
check("the log says it's the auto-update", any("auto-update" in m for m in logs))
os.remove(req); r._upd = None

# held: a Go to under way (could be heading for a boss), Hands off, a hand fight
b = s.bot
b.walking, b.path = True, MPath(title="Go to Fire Giant", steps=[])
logs.clear()
r._auto_next = 0; r._auto_update_tick()
wait(lambda: False, 1)
check("on a Go to: downloaded but no restart yet", not os.path.exists(req) and r._upd and r._upd["state"] == "ready")
check(f"…says so once ({[m for m in logs if 'Auto-update' in m]})",
      sum("once the Go to is done" in m for m in logs) == 1)
b.path = MPath(title="Full_Glades", steps=[])
check("…loop instead: restarts (the safe restart resumes it)", wait(lambda: os.path.exists(req)))
os.remove(req); r._upd = None
b.walking, b.path = False, None
st.hands_off = True
r._auto_next = 0; r._auto_update_tick()
wait(lambda: False, 0.6)
check("Hands off on: waits", not os.path.exists(req))
st.hands_off = False
check("…Hands off off: restarts", wait(lambda: os.path.exists(req)))
os.remove(req); r._upd = None

# not in a lair (regen) room: walking → wait for the next plain room; parked in one → 10 minutes, then go
lair = next(k for k, rm in s.world.rooms.items() if getattr(rm, "lair", None)) if hasattr(s.world, "rooms") else None
plain = (1, 1)
if lair:
    s.state.candidates = [lair]
    b.walking, b.path = True, MPath(title="Full_Glades", steps=[])
    logs.clear()
    r._auto_next = 0; r._auto_update_tick()
    wait(lambda: False, 0.6)
    check(f"walking through a lair room {lair}: waits", not os.path.exists(req)
          and any("out of this lair room" in m for m in logs))
    s.state.candidates = [plain]
    check("…next plain room: restarts", wait(lambda: os.path.exists(req)))
    os.remove(req); r._upd = None
    b.walking, b.path = False, None
    s.state.candidates = [lair]
    r._auto_next = 0; r._auto_update_tick()
    wait(lambda: False, 0.6)
    check("parked in a lair room: waits…", not os.path.exists(req))
    r._upd["ready_t"] = time.time() - 601
    check("…but not past 10 minutes", wait(lambda: os.path.exists(req)))
    os.remove(req); r._upd = None
    s.state.candidates = [plain]
else:
    check("found a lair room to test with", False)

# Skip this version, already current, check failed: quiet, nothing asked
st.update_skip = newer
logs.clear()
r._auto_next = 0; r._auto_update_tick()
check("a version you skipped: left alone", wait(lambda: not r._upd) and not os.path.exists(req))
check("…and nothing logged", not [m for m in logs if "update" in m.lower()])
st.update_skip = ""
updater.check = lambda: None
r._auto_next = 0; r._auto_update_tick()
check("already newest: quiet", wait(lambda: not r._upd) and not [m for m in logs if "update" in m.lower()])
def boom(): raise OSError("offline")
updater.check = boom
r._auto_next = 0; r._auto_update_tick()
check("offline: one line, tries again in an hour", wait(lambda: not r._upd) and any("trying again in an hour" in m for m in logs))

# running from source: never
updater.check = lambda: checks.append(1) or {"version": newer, "asset": "x.zip"}
updater.frozen = lambda: False
n = len(checks)
r._auto_next = 0; r._auto_update_tick()
check("from source: doesn't even look", len(checks) == n and not r._upd)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
