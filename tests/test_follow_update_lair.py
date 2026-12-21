"""Hunt 12-20 (update): following another MudPilot's update (updatesync) while standing in a lair room.

remote._auto_hold lets a character that's parked (not walking) in a lair room go after 10 minutes. It keeps that
clock on the auto-update's _upd — but when following another character's update there is no _upd yet, so every call
started a fresh clock and the 10 minutes never ran out: a character parked in a lair room never followed. Walking
through a lair room still waits for the next plain room; the hourly auto-update's own clock is unchanged."""
import os, sys, time, json, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, updatesync, updater, __version__
from mudpilot.session import Session
from mudpilot import remote as remote_mod
from types import SimpleNamespace
ok = True
skew = [0.0]                       # seconds going by, as remote.py's clock sees them
remote_mod.time = SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("_")})
remote_mod.time.time = lambda: time.time() + skew[0]


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


tmp = tempfile.mkdtemp()
updatesync.UpdateSync.signal_path = staticmethod(lambda: os.path.join(tmp, "update.signal"))
updatesync.hold_path = lambda: os.path.join(tmp, "update.hold")
updater.under_launcher = lambda: True
updater.frozen = lambda: True
st = config.Settings()
st.save = lambda: None
st.my_name = "Evolution"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
s._no_log_file = True
us = updatesync.UpdateSync(s)
s.updatesync = us
logs, started = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, from_bot=False: None
s.on_update_offer = lambda p: None
s.remote.start_update = lambda who, quiet=False: started.append((who, quiet))
us._installed = staticmethod(lambda v: False)
newer = ".".join(__version__.split(".")[:-1] + [str(int(__version__.split(".")[-1]) + 1)])

lair = next((k for k, rm in s.world.rooms.items() if getattr(rm, "lair", None)), None)
check(f"found a lair room to test with ({lair})", lair)
plain = (1, 1)
r = s.remote
b = s.bot
b.walking, b.path = False, None
s.state.candidates = [lair]
check("parked in a lair room: the hold says so", r._auto_hold() == "we're out of this lair room")
skew[0] = 601
check("…10 minutes later it lets it go (no _upd: the clock must be kept between calls)", r._auto_hold() == "")
skew[0] = 0
s.state.candidates = [plain]
r._auto_hold()                     # (out of it, and back in: a fresh 10 minutes)
s.state.candidates = [lair]

# the follow: Revolution updated, 20 s countdown, then held by the lair room
us.offer(newer, "Revolution", "party")
us.pending["until"] = time.time() - 1
us.tick()
check("countdown over, parked in a lair room: waits", us.pending and not started and
      any("out of this lair room" in m for m in logs))
skew[0] = 601                      # 10 minutes parked there
us.pending["until"] = time.time() - 1
us.tick()
check(f"…after 10 minutes it follows ({started})", started == [("Revolution", True)] and not us.pending)

# leaving the lair room resets the clock; walking through one still waits
s.state.candidates = [plain]
skew[0] = 0
check("plain room: no hold", r._auto_hold() == "")
s.state.candidates = [lair]
check("…back in a lair room: a fresh 10 minutes", r._auto_hold() == "we're out of this lair room")
b.walking, b.path = True, SimpleNamespace(title="Full_Glades", steps=[], is_loop=True)
skew[0] = 9999
check("walking through a lair room: waits whatever the clock says", r._auto_hold() == "we're out of this lair room")
skew[0] = 0
b.walking, b.path = False, None
# the hourly auto-update keeps its clock on its own _upd, as before
r._upd = {"state": "ready", "ready_t": time.time() - 601}
check("auto-update with its own clock past 10 minutes: goes", r._auto_hold() == "")
r._upd = {"state": "ready"}
check("auto-update just ready: waits", r._auto_hold() == "we're out of this lair room")
r._upd = None
s.state.candidates = [plain]
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
