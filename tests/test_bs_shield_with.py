"""Dan, 12-20: "with a 1 handed bs weapon a shield is often useful... I'd like mudpilot to eq bs item and shield, then
remove shield and eq smash weapon after bs fires whether or not it lands or wiffs". Settings → Shield with the
backstab weapon: on with the blade, off before the (two-handed) smash weapon goes back on."""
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
st.backstab_weapon, st.main_weapon, st.bs_shield = "silver dagger", "great maul", "kite shield"


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


feed("You are carrying great maul (Weapon Hand), kite shield, silver dagger")
pre, back = b._bs_swap("silver dagger")
check(f"blade then shield on ({pre})", pre == ["eq silver dagger", "eq kite shield"])
check(f"shield off, then the maul after ({back})", back == ["remove kite shield", "eq great maul"])

# the backstab missed / landed: the blade's still in hand — the same way back
b._held = "silver dagger"
pre, back = b._bs_swap("silver dagger")
check(f"holding the blade: nothing to put on ({pre})", pre == [])
check(f"…and the shield still comes off before the maul ({back})", back == ["remove kite shield", "eq great maul"])
b._bs_back = back
sent.clear()
b._bs_unswap()
check(f"unswap sends them in order ({sent})", sent == ["remove kite shield", "eq great maul"])

# shield already worn (a 1-handed main weapon with it): stays on, nothing removed
b._held = "longsword"
st.main_weapon = "longsword"
feed("You are carrying kite shield (Off-Hand), longsword (Weapon Hand), silver dagger")
pre, back = b._bs_swap("silver dagger")
check(f"already wearing it: just the blade ({pre})", pre == ["eq silver dagger"])
check(f"…and it stays after ({back})", back == ["eq longsword"])

# another off-hand item worn: it comes off for the shield and goes back after
st.main_weapon = "great maul"
b._held = "great maul"
feed("You are carrying great maul (Weapon Hand), lantern (Off-Hand), kite shield, silver dagger")
pre, back = b._bs_swap("silver dagger")
check(f"other off-hand item off first ({pre})", pre == ["remove lantern", "eq silver dagger", "eq kite shield"])
check(f"…back on after ({back})", back == ["remove kite shield", "eq great maul", "eq lantern"])

# blank = off (old behaviour)
st.bs_shield = ""
feed("You are carrying great maul (Weapon Hand), kite shield, silver dagger")
b._held = "great maul"; b._bs_shield_on = False
pre, back = b._bs_swap("silver dagger")
check(f"blank: no shield ({pre}, {back})", pre == ["eq silver dagger"] and back == ["eq great maul"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
