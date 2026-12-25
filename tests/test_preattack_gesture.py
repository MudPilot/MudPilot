"""Player report 12-25 (0.8.312): "missed first combat round with badly timed pre-attack (wind)". Paradigm's black
wind answers "You make a sweeping gesture!" then "A cool wind blows throughout the room!" — neither 'you cast' nor the
spell's name, so the attack waited out the fallback and the monsters' round came first. Our own cast gesture now
counts as the spell going off; someone else's gesture or an unrelated 'You ...' line doesn't."""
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



fresh(); mobs = room(3)
c = go(mobs)
check(f"3 monsters: casts wind first ({c})", c and c[0] == "wind")
c = go(mobs)
check(f"no answer yet: waits ({c})", c == [])
b.note_line("Revolution makes a sweeping gesture!")
c = go(mobs)
check(f"someone else's gesture: still waits ({c})", c == [])
b.note_line("You notice 38 gold crowns here.")
c = go(mobs)
check(f"unrelated 'You ...' line: still waits ({c})", c == [])
b.note_line("You make a sweeping gesture!")
c = go(mobs)
check(f"'You make a sweeping gesture!': attacks at once ({c})", c and not any(x.split()[0] == "wind" for x in c))

# the room line on its own (no gesture seen) still leaves it to the fallback, as before
fresh(); mobs = room(3)
go(mobs)
b.note_line("A cool wind blows throughout the room!")
c = go(mobs)
check(f"'cool wind' alone: still waiting on the fallback ({c})", c == [])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
