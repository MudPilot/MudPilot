"""Dan, 12-12: Preview route said "15 dangerous lairs — worst 3 × amazon shaman". Amazon shamans are neutral: no
danger unless provoked. Lair danger counts only monsters we'd attack or that have attacked unprovoked."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_lair_peaceful"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Ranger"; st.attack_neutral = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, w = s.bot, s.world
try:
    os.remove(b._aggr_file())
except OSError:
    pass
b._aggr_set = None
sham = w.monster_names["amazon shaman"]
room = next(k for k, r in w.rooms.items() if r.lair and str(sham["num"]) in (r.lair or "").split(":", 1)[-1].replace(" ", "").split(","))
d = s.danger
d.mob_dpr = lambda r: 200.0; d.my_dpr = lambda r: 10.0; d.observed = lambda r: None
check(f"neutral amazon shaman's lair {room}: no danger", b.lair_danger(room)[2] is None)
st.attack_neutral = True
check("…unless we attack neutrals", (b.lair_danger(room)[2] or {}).get("name") == "amazon shaman")
st.attack_neutral = False
b._learn_aggressive("amazon shaman", sham)
check("…or one has attacked us unprovoked", (b.lair_danger(room)[2] or {}).get("name") == "amazon shaman")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
