"""Report 12-30: the party leader updated, this one's 20 s pop-up said 'Update now' — clicked, nothing happened.
The countdown ended into the automatic follow's hold ("once the Go to is done": a Go to stopped partway holds it
for half an hour). A clicked Update now skips that hold; the countdown running out by itself still keeps it."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, updatesync, updater, __version__
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
tmp = tempfile.mkdtemp()
updatesync.UpdateSync.signal_path = staticmethod(lambda: os.path.join(tmp, "update.signal"))
updatesync.hold_path = lambda: os.path.join(tmp, "update.hold")
updater.under_launcher = lambda: True
updater.frozen = lambda: True
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
us = updatesync.UpdateSync(s); s.updatesync = us
logs, offers, started = [], [], []
s.log = lambda m, *a, **k: logs.append(m)
s.on_update_offer = lambda p: offers.append(p)
s.remote.start_update = lambda who, quiet=False: started.append((who, quiet))
s.remote._auto_hold = lambda: "the Go to is done"
newer = ".".join(__version__.split(".")[:-1] + [str(int(__version__.split(".")[-1]) + 1)])

# the countdown running out by itself: still waits for the Go to
us.offer(newer, "Mayhem", "party")
check("offered", us.pending and offers)
us.pending["until"] = time.time() - 1; us.tick()
check(f"countdown over, Go to stopped partway: held ({logs[-1] if logs else ''})",
      not started and us.pending and any("once the Go to is done" in m for m in logs))
# then the player clicks Update now
us.go_now()
check(f"Update now: starts at once ({started})", started == [("Mayhem", True)] and not us.pending)

# Update now straight from the pop-up, before the countdown ends
us2 = updatesync.UpdateSync(s); s.updatesync = us2; started.clear()
newer2 = newer + ".1"
us2.offer(newer2, "Mayhem", "party")
us2.go_now()
check(f"Update now during the countdown: starts ({started})", started == [("Mayhem", True)])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
