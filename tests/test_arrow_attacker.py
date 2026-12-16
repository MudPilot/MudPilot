"""Mayhem (0.8.253, 12-16, stock board): "The dark goblin archer shoots an arrow at you with their shortbow!" over and
over and the bot never fought back until he typed 'l' — the attack line read as a monster named 'dark goblin archer
shoots an'. A monster attacking with a weapon object ('shoots an arrow at you') goes on the room's list and is fought."""
import os, sys, time
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
for db in ("Paradigm.db", "Stock.db"):
    path = os.path.join(here, "mudpilot", "bundled", db)
    if not os.path.exists(path):
        continue
    st = config.Settings(); st.save = lambda: None; st.my_name = "Mayhem"; st.auto_combat = True
    s = Session(st, world_path=path); s._no_log_file = True
    sent = []
    class T:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): pass
    s.telnet = T(); s._entered = True
    g, b = s.state, s.bot
    if not g.world.identify_monster("dark goblin archer"):
        print(f"(skip {db}: no dark goblin archer)"); continue
    g.candidates = [(1, 1407)]
    line = lambda t: g.feed_line([(t, None)])
    line("The dark goblin archer shoots an arrow at you with their shortbow!")
    mons = [sh for sh, _r in (g.view.monsters if g.view else [])]
    check(f"{db}: archer shooting us is in the room ({mons})", mons == ["dark goblin archer"])
    line("The dark goblin archer shoots an arrow at you, but your armour deflects the blow!")
    mons = [sh for sh, _r in (g.view.monsters if g.view else [])]
    check(f"{db}: a deflected shot doesn't add it twice ({mons})", mons == ["dark goblin archer"])
    line("The wild dog snaps at you with its teeth!")
    mons = [sh for sh, _r in g.view.monsters]
    check(f"{db}: plain attack line still works ({mons})", "wild dog" in mons)
    line("The dark goblin archer shoots an arrow at Somebody with their shortbow!")
    check(f"{db}: shots at strangers ignored", len(g.view.monsters) == 2)
    if db == "Paradigm.db":
        sent.clear()
        for _ in range(12):
            b.tick()
            time.sleep(0.3)
        check(f"{db}: …and it fights ({sent[:8]})", any("archer" in c or "dog" in c for c in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
