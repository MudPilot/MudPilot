"""Dan, 12-16: "I'd like the option to meditate before resting... for healers it doesn't make sense to rest, it's more
efficient to meditate and heal." Rest → 'Meditate first': while mana isn't full it meditates even when it's HP that's
low (the usual out-of-fight heals do the HP); mana full and HP still short → rest."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st); s._no_log_file = True
sent, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
st.auto_rest, st.use_meditate, st.meditate_cmd, st.rest_cmd = True, True, "medi", "rest"
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 60, 100, 30, 90
st.smart_rest = st.auto_regen_gear = st.rest_up_on_tick = st.rest_smart_full = st.rest_on_tick = False
g.set_room((1, 1)); g.in_combat = False
g.max_hp, g.max_ma = 400, 200

def standing(hp, ma):
    g.hp, g.ma = hp, ma
    g.resting = g.meditating = False
    b._rest_begun, b._rest_skip, b._rest_end, b._fled = False, 0, None, False
    b._cool.clear()
    sent.clear()

# HP low, mana half: without the option it rests
st.meditate_first = False
standing(160, 100)                            # 40% HP, 50% mana
b.should_rest([], False)
check(f"option off: low HP → rest ({sent})", sent == ["rest"])
# with it: meditates
st.meditate_first = True
standing(160, 100)
b.should_rest([], False)
check(f"Meditate first: low HP, mana not full → meditate ({sent})", sent == ["medi"])
# mana full, HP low (no heal going out): rests
standing(160, 200)
b.should_rest([], False)
check(f"mana full: rest ({sent})", sent == ["rest"])
# meditating, mana's come back full, HP still low: switches to rest
standing(160, 200)
g.resting = g.meditating = True
b._rest_begun = True
b.should_rest([], False)
check(f"meditating with mana full and HP short: switches to rest ({sent})", sent == ["rest"])
# meditating, mana not full yet: keeps meditating (no rest sent)
standing(160, 150)
g.resting = g.meditating = True
b._rest_begun = True
r = b.should_rest([], False)
check(f"meditating, mana still coming: carries on ({r}, {sent})", r and "rest" not in sent)
# no meditate command: the option does nothing
st.meditate_cmd = ""
standing(160, 100)
b.should_rest([], False)
check(f"no meditate command: rests ({sent})", sent == ["rest"])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
