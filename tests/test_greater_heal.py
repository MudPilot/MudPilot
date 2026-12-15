"""Dan, 12-15: "i'd like a 3rd heal option, minor major and greater... mihe works good for 80-100, mahe for 70-80 and
grhe below 70%". The biggest heal whose line the HP is under goes out; one you can't pay for drops to the next."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
st.heal_cmd, st.heal_pct = "mihe", 100
st.major_heal_cmd, st.major_heal_pct = "mahe", 80
st.greater_heal_cmd, st.greater_heal_pct = "grhe", 70
st.party_heal = True
st.party_heal_cmd, st.party_heal_pct = "mihe {name}", 100
st.party_major_cmd, st.party_major_pct = "mahe {name}", 80
st.party_greater_cmd, st.party_greater_pct = "grhe {name}", 70
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, g = s.bot, s.state
sent = []; b.send = lambda c, *a, **k: sent.append(c)
b.slot_free = lambda: True; b.ready = lambda *a, **k: True
g.in_combat = False; g.max_hp, g.max_ma, g.ma = 200, 131, 131
g.party = {}
def heal_me(hp):
    sent.clear(); g.hp = hp; b._cool.clear()
    b.heal_tick()
    return sent[:1]
check(f"90% HP: minor ({heal_me(180)})", heal_me(180) == ["mihe"])
check(f"75% HP: major ({heal_me(150)})", heal_me(150) == ["mahe"])
check(f"60% HP: greater ({heal_me(120)})", heal_me(120) == ["grhe"])
check(f"full HP: nothing ({heal_me(200)})", heal_me(200) == [])
gr = s.spellbook.find("grhe")
if gr:
    g.ma = max(0, int(gr.get("ManaCost") or 0) - 1)
    mh = s.spellbook.find("mahe")
    check(f"can't pay for greater: the next one down ({heal_me(120)})",
          heal_me(120) == (["mahe"] if mh and int(mh.get("ManaCost") or 0) <= g.ma else ["mihe"]))
    g.ma = 131
st.greater_heal_cmd = ""
check(f"no greater set: major below 80 as before ({heal_me(120)})", heal_me(120) == ["mahe"])
st.greater_heal_cmd = "grhe"
# party
g.hp = 200
g.party = {"Dimebag": {"hp": 100, "t": time.time()}, "Tommy": {"hp": 60, "t": time.time()}}
sent.clear(); b._pheal_at = {}; b.heal_tick()
check(f"Tommy at 60%: party greater ({sent[:1]})", sent[:1] == ["grhe Tommy"])
g.party["Tommy"] = {"hp": 75, "t": time.time() + 1}
sent.clear(); b._pheal_at = {}; b.heal_tick()
check(f"Tommy at 75%: party major ({sent[:1]})", sent[:1] == ["mahe Tommy"])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
