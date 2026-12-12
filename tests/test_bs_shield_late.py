"""A ranger's report (Paradigm, 2026-12-12, 0.8.227.101): "not removing shield before equipping 2 hand bs weapon".
The darkwood shield went on by hand after the last 'i', so the inventory listing still had it in the pack; every
swap to the two-handed heartseeker sent a bare 'eq heartseeker' → "You may not ready a 2-handed weapon with your
darkwood shield worn!", over and over. Wear/remove lines since the last listing (and the item the refusal names)
now count."""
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
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
st.backstab_weapon, st.main_weapon = "heartseeker", "deathcoil"


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


# the last 'i': shield in the pack, deathcoil wielded
feed("You are carrying 8 runic coins, ebon mask (Face), deathcoil (Weapon Hand), darkwood shield, heartseeker, log raft")
# put on by hand afterwards
feed("You are now wearing darkwood shield.")
pre, back = b._bs_swap("heartseeker")
mme_two = pre[:1] == ["remove darkwood shield"]
if not mme_two:
    # MME doesn't call it two-handed: the refusal teaches it — and names what's in the way
    b._bs_back = back
    feed("You may not ready a 2-handed weapon with your darkwood shield worn!")
    pre, back = b._bs_swap("heartseeker")
check("shield worn since the last 'i' comes off first", pre == ["remove darkwood shield", "eq heartseeker"])
check("deathcoil then shield back after", back == ["eq deathcoil", "eq darkwood shield"])

# shield taken off by hand since: not removed again, not put back
b._held = "deathcoil"
feed("You have removed darkwood shield.")
pre, back = b._bs_swap("heartseeker")
check("removed by hand: just eq the blade", pre == ["eq heartseeker"])
check("…and the shield isn't put back on", back == ["eq deathcoil"])

# a fresh listing wins over the remembered lines
feed("You are carrying ebon mask (Face), deathcoil (Weapon Hand), darkwood shield, heartseeker")
pre, back = b._bs_swap("heartseeker")
check("fresh 'i' with the shield in the pack: no remove", pre == ["eq heartseeker"])
feed("You are carrying ebon mask (Face), darkwood shield (Off-Hand), deathcoil (Weapon Hand), heartseeker")
pre, back = b._bs_swap("heartseeker")
check("fresh 'i' with the shield worn: remove first", pre == ["remove darkwood shield", "eq heartseeker"])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
