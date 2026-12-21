"""Hunt 12-20 (gear): weapons on a stock board. The plain game shows a two-hander as "(Two handed)" and a one-hander as
"(Weapon Hand)", and Stock.db gives every weapon MME wear slot 0 (Paradigm.db: 1).
1. Gear modes: Base's sword and Combat's two-hander sat in two different slots, so both were 'wanted' — a plan made
   with the two-hander already in hand wielded the sword; going back to a two-handed Base left the shield on
   ("You may not ready a 2-handed weapon with your … worn!").
2. Gear modes: 'remove <weapon>' went before 'wield <other>' — a wield the game refuses left you bare-handed.
3. Auto regen gear swapped the two-hander in hand for a mana-regen staff from the pack ("never swap the weapon").
4. Item spells: '#etc' with the crozier in the pack sent a bare 'use' (not readied); 'use crozier' put the two-hander
   on over the off-hand cross."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, gearswap
from mudpilot import itemspells as I
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.log = lambda *a, **k: None
w = s.world
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
g = s.gearmodes
st.gear_modes_on = True

# 1. two weapon slots
st.gear_modes = {"base": {"Back": "elven cloak", "Weapon Hand": "jeweled adamantite longsword"},
                 "combat": {"Back": "elven cloak", "Two handed": "blades of balance"}}
s.state.carrying = "elven cloak (Back), blades of balance (Two handed), jeweled adamantite longsword"
check(f"Combat plan with its two-hander already in hand: nothing ({g.plan('combat')})", g.plan("combat") == [])
s.state.carrying = "elven cloak (Back), jeweled adamantite longsword (Weapon Hand), blades of balance"
check(f"…from Base: just the two-hander ({g.plan('combat')})", g.plan("combat") == ["wield blades of balance"])
st.gear_modes = {"base": {"Back": "elven cloak", "Two handed": "blades of balance"},
                 "combat": {"Off-Hand": "darkwood shield", "Weapon Hand": "jeweled adamantite longsword"}}
s.state.carrying = ("elven cloak (Back), darkwood shield (Off-Hand), jeweled adamantite longsword (Weapon Hand), "
                    "blades of balance")
p = g.plan("base")
check(f"back to a two-handed Base: the shield off before the wield ({p})",
      p == ["remove darkwood shield", "wield blades of balance"])
s.state.carrying = "elven cloak (Back), blades of balance (Two handed), jeweled adamantite longsword, darkwood shield"
p = g.plan("combat")
check(f"to Combat: the sword before the shield (the two-hander's still in hand) ({p})",
      p == ["wield jeweled adamantite longsword", "wear darkwood shield"])
# a two-handed Combat weapon doesn't drag Base's shield along
st.gear_modes = {"base": {"Off-Hand": "darkwood shield", "Weapon Hand": "jeweled adamantite longsword"},
                 "combat": {"Two handed": "blades of balance"}}
s.state.carrying = "darkwood shield (Off-Hand), jeweled adamantite longsword (Weapon Hand), blades of balance"
p = g.plan("combat")
check(f"two-handed Combat: shield off, two-hander on ({p})", p == ["remove darkwood shield", "wield blades of balance"])

# 2. never 'remove' the weapon first (Paradigm slot names, one-handers)
st.gear_modes = {"base": {"Weapon Hand": "jeweled adamantite longsword"},
                 "combat": {"Weapon Hand": "emerald-hilted rapier"}}
s.state.carrying = "jeweled adamantite longsword (Weapon Hand), emerald-hilted rapier"
p = g.plan("combat")
check(f"weapon swap: wield only, no bare-handed moment ({p})", p == ["wield emerald-hilted rapier"])

# 3. regen gear leaves the two-hander alone
on, back, _n = gearswap.plan(w, "phoenix feather (Neck), blades of balance (Two handed), silverwood staff", 0, 1, 30)
check(f"meditate set: the weapon in hand stays ({on})", not any("staff" in c or "balance" in c for c in on + back))

# 4. item spells
inv = "platinum mace (Weapon Hand), large silvery cross (Off-Hand), emerald-tipped crozier, rope and grapple"
seq = I.expand(w, "#etc", inv)
check(f"#etc from the pack: off-hand off, crozier on, use, both back ({seq})", seq == [
    "remove large silvery cross", "eq emerald-tipped crozier", "use emerald-tipped crozier",
    "eq platinum mace", "eq large silvery cross"])
seq = I.ready_use(w, "use crozier", inv)
check(f"'use crozier': the cross comes off first too ({seq})", seq and seq[0] == "remove large silvery cross")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
