"""Dan, 12-15: "can we also have a slot for a bless spell to cast only if above a certain % of mana." Each Bless
spells / Party bless slot has a Min MA % box; blank = the 'Don't bless below MA %' line, a number wins over it."""
import os, sys, time, types
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter as tk
from mudpilot.app import App
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# --- the slots save it
root = tk.Tk(); root.withdraw()
cfg = types.SimpleNamespace(buffs=[], party_blesses=[], save_quietly=lambda log=None: None)
app = object.__new__(App)
app.root, app.s, app._save_after = root, types.SimpleNamespace(settings=cfg), None
app.add_log = lambda *a: None
app._ui_pending = lambda *a: None
app._save_and_log = lambda *a: None
mk = lambda v="": tk.StringVar(value=v)
app.sb_vars = [(tk.BooleanVar(), mk("bles"), mk("0")), (tk.BooleanVar(), mk("prot"), mk("0"))]
app.sb_mvars = [mk("60"), mk("")]
app.pb_vars = [(tk.BooleanVar(), mk("gpro"), mk("0")), (tk.BooleanVar(), mk("prot {name}"), mk("0"))]
app.pb_mvars = [mk("70%"), mk("")]
app._sb_apply(); app._pb_apply()
b = {x["cast"]: x for x in cfg.buffs}
check(f"self bless slot with 60: saved ({b['bles']})", b["bles"].get("min_mana_pct") == 60)
check("blank slot: no floor of its own (the general line)", "min_mana_pct" not in b["prot"])
p = {x["cast"]: x for x in cfg.party_blesses}
check(f"party slot with '70%': saved ({p['gpro']})", p["gpro"].get("min_mana_pct") == 70)
check("blank party slot: none of its own", "min_mana_pct" not in p["prot {name}"])
app.sb_mvars[0].set(""); app._sb_apply()
check("cleared again: back to the general line", "min_mana_pct" not in {x["cast"]: x for x in cfg.buffs}["bles"])
root.destroy()

# --- the party bless tick follows it
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
g, x = s.state, s.bot.x
g.party = {"Dimebag": {}, "Tommy": {}}; g.in_combat = False
g.max_ma, g.ma = 100, 50
st.bless_min_mana_pct = 25; st.party_bless_min_mana_pct = 0
sent = []; x.send = lambda c, *a, **k: sent.append(c)
s.bot.slot_free = lambda: True; s.bot.ready = lambda *a, **k: True
s.bot.spell_for_cast = lambda c: None
st.party_blesses = [{"cast": "gpro", "secs": 60, "enabled": True, "min_mana_pct": 70}]
x._pblessed = {}
x.party_bless_tick()
check(f"party slot at 70%, mana 50%: held ({sent})", not sent)
st.party_blesses = [{"cast": "gpro", "secs": 60, "enabled": True, "min_mana_pct": 10}]
g.ma = 20
x.party_bless_tick()
check(f"party slot at 10%, mana 20% (under the general 25%): its own floor wins, cast ({sent})", sent == ["gpro"])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
