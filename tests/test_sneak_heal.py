"""Dan, 2026-12-09: "healing while sneaking by should only happen in non regen rooms and it should sneak immediately
after... the second he steps foot into the room... kind of a grme;sn double simultaneous command"."""
import os, sys, time, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Revolution"; cfg.auto_combat = True
s = Session(cfg); s._no_log_file = True
sent = []
s.send = lambda c, *a, **k: sent.append(c)
s.bot.log = s.log = lambda *a, **k: None
b, st = s.bot, s.state
cfg.auto_heal = True; cfg.heal_cmd = "grme"; cfg.heal_pct = 70; cfg.major_heal_cmd = ""; cfg.sneak_cmd = "sn"
cfg.party_heal = False; cfg.smart_rest = False; cfg.heal_min_ma_rest = 0; cfg.heal_min_ma_fight = 0
st.max_hp, st.hp, st.max_ma, st.ma = 100, 60, 100, 100
b.slot_free = lambda: True
s.partysync.sneakby_leader = lambda: "Miserable"
b.walking = False
w = s.world
quiet = next(k for k, r in w.rooms.items() if not r.lair) if hasattr(w, "rooms") else (1, 1)
lair = next((k for k, r in w.rooms.items() if r.lair), None) if hasattr(w, "rooms") else None
orc = ("orc", {"name": "orc", "abils": {}, "exp": 100, "hp": 50})

st.candidates = [quiet]
st.view = types.SimpleNamespace(monsters=[orc], items=[], players=[], exits=[])
sent.clear(); b._cool["heal"] = 0
check(f"following a sneaking leader, monsters here: no heal ({sent})", not b.heal_tick() and "grme" not in sent)
st.hp = 25; sent.clear(); b._cool["heal"] = 0
check(f"…unless I'm under 30% ({sent})", b.heal_tick() and "grme" in sent)
st.hp = 60
st.view = types.SimpleNamespace(monsters=[], items=[], players=[], exits=[])
sent.clear(); b._cool["heal"] = 0
check(f"quiet room: heal, then sneak straight after ({sent})", b.heal_tick() and sent[-2:] == ["grme", "sn"])
if lair:
    st.candidates = [lair]; sent.clear(); b._cool["heal"] = 0
    check(f"an empty lair room: no heal ({sent})", not b.heal_tick() and "grme" not in sent)
st.candidates = [quiet]
s.partysync.sneakby_leader = lambda: None; cfg.auto_sneak = False
st.view = types.SimpleNamespace(monsters=[orc], items=[], players=[], exits=[])
sent.clear(); b._cool["heal"] = 0
check(f"not sneaking: heals beside monsters as before, no sn ({sent})", b.heal_tick() and sent == ["grme"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
