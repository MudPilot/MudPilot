"""Hunt 12-20 (gear): the backstab blade set in Settings isn't in the pack any more (given away, sold). Walking with
backstabs + sneak on sent 'eq <blade>' every 5 s and re-sneaked after each (the 'eq' was taken to end the sneak);
every fight opened with a plain attack because the "swap" would end the sneak. With the blade missing by the last
'i': no swap — backstab with what's in hand."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b = s.bot
b.log = lambda m, *a, **k: None
b.send = lambda c, *a, **k: sent.append(c)
st.backstab_weapon, st.main_weapon = "emerald-hilted rapier", "great maul"
st.auto_sneak = st.bs_attacks = True


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


feed("You are carrying great maul (Weapon Hand), kite shield, rope and grapple")
b._held = None; b._inv_stale = False
sent.clear()
for _ in range(3):
    b._cool.pop("bs_ready", None)
    b._bs_ready()
check(f"walking: no 'eq' of a blade we don't have ({sent})", not any(c.startswith("eq ") for c in sent))
pre, back = b._bs_swap("emerald-hilted rapier")
check(f"the fight: backstab with what's in hand ({pre}, {back})", pre == [] and back == [])

# in the pack: swaps as before
feed("You are carrying great maul (Weapon Hand), kite shield, emerald-hilted rapier")
b._inv_stale = False
sent.clear(); b._cool.pop("bs_ready", None)
b._bs_ready()
check(f"in the pack: it goes on ({sent})", "eq emerald-hilted rapier" in sent)
# a gear change since the last 'i' (stale listing): trust the setting
feed("You are carrying great maul (Weapon Hand), kite shield")
b._inv_stale = True; b._held = "great maul"
pre, _back = b._bs_swap("emerald-hilted rapier")
check(f"listing out of date: still tries ({pre})", pre == ["eq emerald-hilted rapier"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
