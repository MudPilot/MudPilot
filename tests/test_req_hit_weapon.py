"""Dan 12-25: monsters only a certain weapon hurts (MME ReqToHit) — "dao lord needs melee with a red iron weapon …
spectral knight, must attack it with enchanted dagger, tommy can't kick or punch it … gulgulthra, regular melee
whether its priest or mystic or warrior. This should be default across the board." No spells at them; the matching
weapon wielded if carried and swung with a plain attack; none carried = regular melee."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
sent = []
b.send = lambda c, *a, **k: sent.append(c)
logs = []
b.log = lambda m, *a, **k: logs.append(m)
st.attack_cmd = "kick {target}"; st.auto_combat = True
st.attack_spells = ["mmis"]; st.auto_spells = True
g.char_class = "Mystic"; g.level = 40; g.max_ma, g.ma = 100, 100; g.max_hp, g.hp = 300, 300
def fight(name, carrying):
    rec = w.monster_names[name.lower()]
    g.view = SimpleNamespace(monsters=[(rec["name"], rec)], name="x", t=time.time() - 5, items=[], exits=set(), players=[])
    g.carrying = carrying; g.in_combat = False
    b._melee_on = False; b._attack_sent_at = 0; b._cool = {}; b._inv_stale = False; b._held = None
    sent.clear()
    b.fight([(rec["name"], rec)])
    return list(sent)
out = fight("spectral knight", "fur cloak (Back), enchanted dagger")
check(f"spectral knight: wields the enchanted dagger first ({out})", out[:1] == ["eq enchanted dagger"])
out = fight("spectral knight", "fur cloak (Back), enchanted dagger (Weapon Hand)")
check(f"…then a plain attack with it, not a kick ({out})", out == ["a spectral knight"])
out = fight("Dao Lord", "fur cloak (Back), red iron hammer, darkwood staff (Weapon Hand)")
check(f"Dao Lord: the red iron weapon ({out})", out[:1] == ["eq red iron hammer"])
out = fight("Gulgulthra", "fur cloak (Back)")
check(f"Gulgulthra, no weapon for it: regular melee (a kick for a mystic), no spells ({out})", out[0].lower() == "kick gulgulthra" and len(out) == 1)
out = fight("orc", "fur cloak (Back)") if "orc" in w.monster_names else ["n/a"]
check(f"an ordinary monster is untouched ({out[:2]})", not any(c.startswith("eq ") for c in out))
st.attack_cmd = "bash {target}"
out = fight("spectral knight", "fur cloak (Back), enchanted dagger (Weapon Hand)")
check(f"bash / smash / backstab are fine with the weapon in hand ({out})", out and out[-1].lower().startswith(("bash", "bs", "backstab")))
st.attack_cmd = "kick {target}"
w.paradigm = True
out = fight("spectral knight", "fur cloak (Back), enchanted dagger")
check(f"Paradigm: left alone ({out[:2]})", "eq enchanted dagger" not in out)
w.paradigm = False
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
