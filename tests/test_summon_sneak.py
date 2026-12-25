"""'@sneakby on/off' and '@summon sneak' (Dan, 12-24): get a member over to you sneaking past everything, then back to
how their Combat button was when they get there."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"
st.auto_combat, st.sneak_by, st.known_stealth = True, False, 40
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, g, rc = s.bot, s.state, s.remote
b.self_non_sneaker = lambda: False
sent = []
s.send = lambda c, *a, **k: sent.append(c)
rc.reply = lambda *a, **k: None
gone = []
b.goto = lambda room, *a, **k: (gone.append(tuple(room)), setattr(b, "walking", True), True)[2]
b.stop = lambda *a, **k: None
check(f"@sneakby says which ({rc.c_sneakby('Dan', '')})", "Fight" in rc.c_sneakby("Dan", ""))
check(f"@sneakby on ({rc.c_sneakby('Dan', 'on')})", st.sneak_by and st.auto_combat and b.combat_mode() == "sneak")
check(f"@sneakby off ({rc.c_sneakby('Dan', 'off')})", not st.sneak_by and b.combat_mode() == "fight")
g.candidates = [(3, 605)]
r = rc.c_summon("Dan", "sneak 3 601")
check(f"@summon sneak 3 601: walks over sneaking ({r})", gone[-1:] == [(3, 601)] and b.combat_mode() == "sneak"
      and "sneaking" in r)
g.candidates = [(3, 601)]; b.walking = False
rc._summon_tick()
check("there: back to Fight", b.combat_mode() == "fight" and rc._summon is None)
# combat off before: back to Run
st.auto_combat = False
g.candidates = [(3, 605)]
rc.c_summon("Dan", "3 601 sneak")
check("from Run: Sneak by on the way", b.combat_mode() == "sneak")
g.candidates = [(3, 601)]; b.walking = False
rc._summon_tick()
check("there: back to Run", b.combat_mode() == "run")
# no room given: asks, and the answer with the room still sneaks
st.auto_combat = True
g.candidates = [(3, 605)]
r = rc.c_summon("Dan", "sneak")
check(f"'@summon sneak' alone asks where ({r[:30]})", r == rc.SUMMON_ASK)
rc.c_summon("Dan", "3 601")
check("…and the reply with the room still comes over sneaking", b.combat_mode() == "sneak")
g.candidates = [(3, 601)]; b.walking = False
rc._summon_tick()
# can't sneak
st.known_stealth = 0
g.candidates = [(3, 605)]
r = rc.c_summon("Dan", "sneak 3 601")
check(f"no stealth: comes over anyway, says why ({r})", "not sneaking" in r and b.combat_mode() == "fight")
check(f"@sneakby on with no stealth says so ({rc.c_sneakby('Dan', 'on')})", "can't" in rc.c_sneakby("Dan", "on"))
# the sender's side adds our room to '@summon sneak'
s2 = Session(config.Settings(), world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s2._no_log_file = True
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.out = []
    def send_line(self, x): self.out.append(x)
    def close(self): pass
s2.telnet = Tel(); s2._entered = True; s2.settings.save = lambda: None
s2.state.candidates = [(3, 601)]
s2.send("/Tommy @summon sneak")
check(f"sender adds the room ({s2.telnet.out[-1:]})", any(x.startswith("/Tommy @summon sneak 3 601") for x in s2.telnet.out))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
