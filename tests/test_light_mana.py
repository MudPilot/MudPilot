"""Dan, 2026-12-30 (Miserable on Omniverse, MA=1): the Light command 'star' went out every 20 s — 557 times in a day —
and every time got 'You do not have enough mana to cast that spell.' A light spell now waits until there's mana for it."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.gamestate import RoomView
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
sent, logs = [], []
s.log = lambda *a, **k: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
st.auto_light, st.light_cmd = True, "star"
b.spell_for_cast = lambda cmd: {"Name": "starlight", "ManaCost": 4} if cmd == "star" else None
b.slot_free = lambda: True
g.in_combat = False
g.view = RoomView("(dark)", {"E"})

g.ma, g.max_ma = 1, 60
b._light_next = 0
check("dark, MA 1, starlight costs 4: not sent", not b.misc_tick() and "star" not in sent)
check(f"…says why ({logs[-1:]})", any("needs 4 mana" in m for m in logs))
check("…'light ahead' holds too", not b._light_cast_ok(time.time()))

g.ma = 5
b._light_next = 0
sent.clear()
b.misc_tick()
check(f"MA 5: sent ({sent})", sent[:1] == ["star"])

g.ma, g.max_ma = 0, 0
b._light_next = 0
sent.clear()
b.misc_tick()
check(f"mana not known yet: sent ({sent})", sent[:1] == ["star"])

g.ma, g.max_ma = 0, 60
st.light_cmd = "light torch"
b._light_next = 0
sent.clear()
b.misc_tick()
check(f"a torch (not a spell) at MA 0: sent ({sent})", sent[:1] == ["light torch"])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
