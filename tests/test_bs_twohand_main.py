"""12-20, a stock-board ranger (trace 16:27-16:35): usual weapon blades of balance (two-handed), backstab blade the
jeweled adamantite longsword, and a blackened wrist guard put on by hand with the blade. Every fight went out as
'eq blades of balance' + 'smash X' and the game said "You may not ready a 2-handed weapon with your blackened wrist
guard worn!" — the usual weapon never went back on. The off-hand item has to come off before the two-hander."""
import os, sys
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
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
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
st.backstab_weapon, st.main_weapon = "jeweled adamantite longsword", "blades of balance"


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


# the trace: blade in hand, the wrist guard on by hand, then the listing
feed("You are now holding jeweled adamantite longsword.",
     "You are now wearing blackened wrist guard.",
     "You are carrying phoenix feather (Neck), elven cloak (Back), blackened wrist guard (Off-Hand), "
     "jeweled adamantite longsword (Weapon Hand), black fang, blades of balance, rope and grapple")
sent.clear()
b._bs_back = None
check("unswap after a restart / walk: done", b._bs_unswap())
check(f"off-hand item off before the two-hander ({sent})",
      sent == ["remove blackened wrist guard", "eq blades of balance"])

# from a backstab's own 'back' list (blade still in hand, guard on)
b._held = "jeweled adamantite longsword"
pre, back = b._bs_swap("jeweled adamantite longsword")
check(f"holding the blade: nothing to put on ({pre})", pre == [])
check(f"…and the guard comes off before the blades ({back})",
      back == ["remove blackened wrist guard", "eq blades of balance"])

# a one-handed usual weapon: the off-hand item stays (nothing to free)
st.main_weapon = "emerald-hilted rapier"
pre, back = b._bs_swap("jeweled adamantite longsword")
check(f"one-handed usual weapon: the guard stays ({back})", back == ["eq emerald-hilted rapier"])

# a two-hander MME doesn't call one: learnt from the game's refusal after our own 'eq'
st.main_weapon = "magical quartz rod"
b._bs_back = None
b._held = "jeweled adamantite longsword"
sent.clear()
b._bs_unswap()
feed("You may not ready a 2-handed weapon with your blackened wrist guard worn!")
sent.clear()
b._held = "jeweled adamantite longsword"
b._bs_unswap()
check(f"…next time the guard comes off first ({sent})",
      sent == ["remove blackened wrist guard", "eq magical quartz rod"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
