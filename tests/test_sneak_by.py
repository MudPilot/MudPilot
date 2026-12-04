"""0.8.227.25 Sneak by (Dan, 2026-12-02: "a way to conveniently turn off combat for 100 rooms. Or a way to only attack
if the character can't sneak by, sneak breaks, or see hidden monsters will break sneak"): sneak every step and walk
past monsters; fight when not sneaking, when one sees hidden (MME 57), or when hit.
0.8.227.31 (Dan, 2026-12-04, Option A): one of the Combat button's three ways (Fight / Sneak by / Run), on until you
switch it, and a room too stacked to win is run through instead ("they'll need to keep running for their life")."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.auto_combat = True
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
logs = []
_log = b.log
b.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))
b._held_now = lambda: False

orc = ("orc", {"name": "orc", "abils": {}, "exp": 100, "hp": 50})
seer = ("cave bear", {"name": "cave bear", "abils": {57: 0}, "exp": 100, "hp": 80})
seer_str = ("goblin", {"name": "goblin", "abils": {"57": 0}, "exp": 100, "hp": 30})

# a character the danger sum can judge: 300 HP, kills 40 a round, each monster hits 10 a round
g.max_hp = g.hp = 300; g.char_class = "Mage"
d = s.danger
d.mob_dpr = lambda r: 10.0
d.my_dpr = lambda r: 40.0
d.party_factor = lambda: 1.0

check("Fight: nothing filtered", b._sneak_by_filter([orc], False) == [orc] and b.combat_mode() == "fight")
st.sneak_by = True
check("Sneak by mode", b.combat_mode() == "sneak")
b.walking = True
g.candidates = [(1, 1)]
b._sneak_by_count()
check("on: said so", any("Sneak by: sneaking past monsters" in m for m in logs))
g.sneaking = True
check("sneaking: walks past an orc", b._sneak_by_filter([orc], False) == [])
check("…logged", any("sneaking past orc" in m for m in logs))
check("hit: fights", b._sneak_by_filter([orc], True) == [orc])
check("a monster that sees hidden: fights the room", b._sneak_by_filter([orc, seer], False) == [orc, seer])
check("…SeeHidden as a string key too", b._sneak_by_filter([seer_str], False) == [seer_str])
g.sneaking = False
check("sneak broke: fights", b._sneak_by_filter([orc], False) == [orc])
g.sneaking = True
b.walking = False
check("not walking (resting, following): fights as usual", b._sneak_by_filter([orc], False) == [orc])
b.walking = True

# no room count any more
for i in range(150):
    g.candidates = [(1, 100 + i)]; b._sneak_by_count()
check("150 rooms on: still on", st.sneak_by and b.combat_mode() == "sneak")

# grossly stacked: a see-hidden monster with 12 bears → keep running
g.candidates = [(1, 500)]
stack = [seer] + [("cave bear", dict(seer[1])) for _ in range(11)]
stacked, est, hp = b._sneak_stacked(stack)
check(f"12 bears too stacked (~{round(est)} dmg vs {hp} HP)", stacked)
check("stacked + sees hidden: keeps running", b._sneak_by_filter(stack, False) == [])
check("…and says why", any("too much to fight" in m and "running on" in m for m in logs))
check("…walks on out of combat", b._sneak_running())
g.resting = False; g.in_combat = True
check("…no resting there", b.should_rest([], False) is False)
check("stacked + attacked: still runs", b._sneak_by_filter(stack, True) == [])
b._held_now = lambda: True
check("held: can't run, so fights", b._sneak_by_filter(stack, True) == stack)
b._held_now = lambda: False
g.hp = 12
check("badly hurt: even one bear is too much", b._sneak_by_filter([seer], False) == [])
g.hp = 300
check("one bear, healthy: fights it", b._sneak_by_filter([seer], False) == [seer] and not b._sneak_running())
g.candidates = [(1, 501)]
b._sneak_by_filter([orc], False)
check("next room: not running any more", not b._sneak_running())
g.in_combat = False

# Run: Combat off wins, nothing fought, Sneak by filter steps aside
st.auto_combat = False
check("Run mode", b.combat_mode() == "run")
check("Run: filter leaves it to Combat off", b._sneak_by_filter([orc], False) == [orc])
st.auto_combat = True; st.sneak_by = False
b._sneak_by_count()
check("back to Fight: fights", b._sneak_by_filter([orc], False) == [orc] and b.combat_mode() == "fight")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
