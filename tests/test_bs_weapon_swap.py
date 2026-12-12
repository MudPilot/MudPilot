"""A ranger's reports (Paradigm, 2026-12-11, 0.8.227.87), backstab weapon 'heartseeker' (two-handed), usual weapon
deathcoil + darkwood shield:
1. "can't switch to 2 hand backstab weapon when using 1h+off-hand" — 'eq heartseeker' → "You may not ready a 2-handed
   weapon with your darkwood shield worn!" every attack. The off-hand item now comes off first and goes back after.
2. "trying to equip bs weapon already equipped" — a backstab that didn't land ("Your command had no effect.") never
   put deathcoil back, so the next backstab took heartseeker for the usual weapon and sent 'eq heartseeker' over and
   over ("You do not have heartseeker left unequipped")."""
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
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
st.backstab_weapon = "heartseeker"


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


PACK = ("9 runic coins, ebon mask (Face), darkwood shield (Off-Hand), deathcoil (Weapon Hand), "
        "heartseeker, rope and grapple")
g.carrying = PACK

# heartseeker is it a two-hander per MME? Either way, the game's refusal teaches it.
pre, back = b._bs_swap("heartseeker")
mme_two = pre[:1] == ["remove darkwood shield"]
print("MME says two-handed:", mme_two, pre, back)
if not mme_two:
    b._bs_back = back
    feed("You may not ready a 2-handed weapon with your darkwood shield worn!")
    check("refusal clears the swap-back (nothing changed hands)", not b._bs_back)
    pre, back = b._bs_swap("heartseeker")
check("shield off, then the blade", pre == ["remove darkwood shield", "eq heartseeker"])
check("weapon then shield back after", back == ["eq deathcoil", "eq darkwood shield"])

# (12-12, Dan: keep the blade on after a fight) a backstab that didn't land leaves the blade in hand; the usual
# weapon goes back only when the next attack isn't a backstab (test_bs_opener)
b._bs_back = back; sent.clear()
feed("Your command had no effect.")
check("'no effect': blade stays in hand", sent == [] and b._bs_back)
b._bs_back = None

# left holding the blade (e.g. the swap-back got lost): no 'eq heartseeker', and the usual weapon still goes back
g.carrying = ("ebon mask (Face), heartseeker (Weapon Hand), deathcoil, darkwood shield, "
              "rope and grapple")
pre, back = b._bs_swap("heartseeker")
check("already holding it: no eq", pre == [])
check("…but deathcoil and the shield still go back", back == ["eq deathcoil", "eq darkwood shield"])

# a one-handed blade with no off-hand: the plain swap, as before
st.backstab_weapon = "shortsword"
g.carrying = "longsword (Weapon Hand), shortsword"
b._bs_off = ""
pre, back = b._bs_swap("shortsword")
check("one-hander: just eq", pre == ["eq shortsword"])
check("one-hander: usual weapon back", back == ["eq longsword"])
b._bs_back = back; sent.clear()
feed("*Combat Engaged*")
check("not on *Combat Engaged* (the eq would end combat before the backstab lands)", sent == [] and b._bs_back)
feed("You surprise loose an arrow and strike nasty thief for 443 damage!")
check("the backstab lands: nothing swapped from the line itself (fight() does it if the fight goes on)",
      sent == [] and b._bs_back)
feed("*Combat Off*")
check("fight over: blade stays on for the next backstab", sent == [] and b._bs_back)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
