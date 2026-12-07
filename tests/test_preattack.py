"""qzyphus (12-02) feature request, Dan OK'd: "for spells such as wind, pclo: at threshold of X mobs in room, cast room
curse (successfully) once before normal combat routine". The pre-attack spell now goes out for a melee character
(combat spells / Nuke off), only at 'pre_attack_min_mobs' or more monsters, again after a fizzle (3 tries), and the
attack waits for its round."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzy"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
w, b, g = s.world, s.bot, s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# a melee character: combat on, no attack spells, Nuke off
st.char_class = "Warrior"; st.auto_combat = True; st.auto_nuke = False; st.auto_spells = False; st.attack_spells = []
st.max_off_casts = 0; st.auto_preattack = True; st.pre_attack_spell = "wind"; st.pre_attack_min_mobs = 3
st.spell_round_secs = 4.5
g.level = 20; g.max_ma = 100; g.ma = 100; g.max_hp = 200; g.hp = 200
bear = w.monster_names["cave bear"]


def room(n):
    mobs = [("cave bear", bear)] * n
    g.view = RoomView("Somewhere", {"N"}, list(mobs), [], [], time.time()); g.view_seq += 1
    return mobs


def fresh():
    b._pre_done, b._pre_tries, b._pre_sent = False, 0, 0.0
    b._melee_on, b._attack_cmd, b._last_spell = False, None, None
    b._cool.clear(); g.in_combat = False; b._attack_sent_at = 0


def go(mobs):
    sent.clear(); b._cool.clear(); b._attack_sent_at = 0
    b._last_spell_at = 0     # (each go() is a new round: the spell slot is free — fight_openers 12-06 waits for it)
    b.fight(mobs)   # (time doesn't pass here)
    return list(sent)


# under the threshold: straight to melee
fresh(); mobs = room(2)
c = go(mobs)
check(f"2 monsters (threshold 3): no curse, melee ({c})", not any(x.split()[0] == "wind" for x in c) and c)

# at the threshold: the curse first, even with spells/Nuke off
fresh(); mobs = room(3)
c = go(mobs)
check(f"3 monsters: casts wind first ({c})", c and c[0] == "wind")
c = go(mobs)
check(f"its round not shown yet: no attack over the top of it ({c})", c == [])

# fizzle → again (try 2)
b.note_line("You attempt to cast black wind, but fail.")
c = go(mobs)
check(f"fizzled: casts it again ({c})", c and c[0] == "wind")
# lands → melee from then on, never again this fight
b.note_line("You cast black wind!")
g.in_combat = True
c = go(mobs)
check(f"landed: melee now ({c})", c and not any(x.split()[0] == "wind" for x in c))
c = go(mobs)
check(f"once a fight: not cast again ({c})", not any(x.split()[0] == "wind" for x in c))

# the room message (no "You cast ...") also means it went off
fresh(); mobs = room(3)
c = go(mobs)
b.note_line("A black wind sweeps throughout the room!")
g.in_combat = True
c = go(mobs)
check(f"'black wind sweeps throughout the room' counts as cast: melee now ({c})", c == ["a cave bear"])

# three fizzles → gives up and fights
fresh(); mobs = room(4)
for i in range(3):
    c = go(mobs)
    check(f"try {i + 1}: wind ({c})", c and c[0] == "wind")
    b.note_line("You attempt to cast black wind, but fail.")
c = go(mobs)
check(f"3 fizzles: fights without it ({c})", c and not any(x.split()[0] == "wind" for x in c))

# no mana for it: melee, no wait
fresh(); mobs = room(3); g.ma = 10
c = go(mobs)
check(f"10 mana (wind costs 30): melee ({c})", c and not any(x.split()[0] == "wind" for x in c))
g.ma = 100

# PreAttack button off: never
fresh(); st.auto_preattack = False; mobs = room(5)
c = go(mobs)
check(f"PreAttack off: no curse ({c})", not any(x.split()[0] == "wind" for x in c))
st.auto_preattack = True

# already fighting when the monsters show up: it's an opener, not mid-fight
fresh(); g.in_combat = True; mobs = room(3)
c = go(mobs)
check(f"fight already on: no curse ({c})", not any(x.split()[0] == "wind" for x in c))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
