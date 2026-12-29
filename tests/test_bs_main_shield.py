"""Dan, 12-28: a shield slot for the backstab but none for melee. Settings → Shield with the normal weapon: on with
the normal weapon after the backstab; the same shield for both stays on; none with a two-handed normal weapon."""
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
st.backstab_weapon, st.main_weapon = "silver dagger", "longsword"


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


def swap(carry, bs_sh="", main_sh="", held="longsword"):
    st.bs_shield, st.main_shield = bs_sh, main_sh
    b._held, b._bs_shield_on, b._wear_seen = held, False, {}
    feed("You are carrying " + carry)
    return b._bs_swap("silver dagger")


# Dan, 12-28: a shield for the backstab, a different one for melee
pre, back = swap("longsword (Weapon Hand), buckler, kite shield, silver dagger", "buckler", "kite shield")
check(f"blade + backstab shield ({pre})", pre == ["eq silver dagger", "eq buckler"])
check(f"backstab shield off, sword + melee shield on ({back})",
      back == ["remove buckler", "eq longsword", "eq kite shield"])
# the same shield for both: on with the blade, stays on
pre, back = swap("longsword (Weapon Hand), kite shield, silver dagger", "kite shield", "kite shield")
check(f"same shield: on with the blade ({pre})", pre == ["eq silver dagger", "eq kite shield"])
check(f"…and stays on ({back})", back == ["eq longsword"])
# melee shield only, not worn yet: goes on with the sword
pre, back = swap("longsword (Weapon Hand), kite shield, silver dagger", "", "kite shield")
check(f"melee shield only: on after the backstab ({back})", back == ["eq longsword", "eq kite shield"])
# melee shield already worn and nothing came off: not sent again
pre, back = swap("longsword (Weapon Hand), kite shield (Off-Hand), silver dagger", "", "kite shield")
check(f"already worn: not sent again ({back})", back == ["eq longsword"])
# taken off for the backstab (Take my shield off): back on once
st.bs_remove_shield = True
pre, back = swap("longsword (Weapon Hand), kite shield (Off-Hand), silver dagger", "", "kite shield")
check(f"took it off for the blade ({pre})", pre == ["remove kite shield", "eq silver dagger"])
check(f"…on once after ({back})", back == ["eq longsword", "eq kite shield"])
st.bs_remove_shield = False
# a two-handed normal weapon gets no shield
b._bs_two = {"longsword"}
pre, back = swap("longsword (Weapon Hand), buckler, kite shield, silver dagger", "buckler", "kite shield")
check(f"two-handed normal weapon: no melee shield ({back})", "eq kite shield" not in back and "eq longsword" in back)
b._bs_two = set()
# blank: old behaviour
pre, back = swap("longsword (Weapon Hand), kite shield, silver dagger", "kite shield", "")
check(f"blank melee shield: backstab shield comes off as before ({back})", back == ["remove kite shield", "eq longsword"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
