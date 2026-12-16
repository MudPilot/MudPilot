"""Dan, 2026-12-07 + a report ("spamming enter when idle"): standing in the bank MudPilot pressed Enter every 6 s
(refresh_secs) for hours. Idle — not walking, resting, fighting, no monsters — it's a keep-alive every 8 minutes."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda *a, **k: None
check(f"default keep-alive: 8 minutes ({st.idle_refresh_secs})", st.idle_refresh_secs == 480)
g.candidates = [(16, 320)]
g.view = RoomView("Bank", ["north"]); g.view.monsters = []
b.walking = False; g.resting = False; g.in_combat = False
check("standing in the bank is idle", b._idle_here())
g.view.monsters = [("giant rat", None)]
b.attackable = lambda: [("giant rat", None)]  # one we'd fight
check("a monster here: not idle (keep looking every few seconds)", not b._idle_here())
b.attackable = lambda: []                     # one we won't fight (a boss we stop short of, an ignored mob)
check("a monster we won't fight (the aged titan): still idle — no 'l' every 6 s", b._idle_here())
del b.attackable
g.view.monsters = []
b.walking = True
check("walking: not idle", not b._idle_here())
b.walking = False; g.resting = True
check("resting: not idle", not b._idle_here())
g.resting = False

# the real tick: a room last seen 30 s ago
type(s.telnet).connected = property(lambda self: True)
b.paused = False
import mudpilot.automation as A
dbg = []
sent = []
b.send = lambda c, *a, **k: sent.append(c)
def tick_sends(walking):
    sent.clear()
    b.walking = walking
    g.view.t = time.time() - 30
    g.need_refresh = False
    b._cool.pop("refresh", None)
    try:
        b.tick()
    except Exception as e:
        print("   tick:", type(e).__name__, e)
    return "" in sent
check("idle in the bank, 30 s since the last look: no Enter", not tick_sends(False))
g.view.t = time.time() - 500
b._cool.pop("refresh", None); sent.clear()
try:
    b.walking = False; b.tick()
except Exception as e:
    print("   tick:", e)
check(f"idle 500 s: the keep-alive Enter goes ({sent})", "" in sent)
b.walking = False
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
