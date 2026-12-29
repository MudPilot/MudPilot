"""Report 12-29 (a sneaking ranger, Pre-attack spell pclo at 4+ monsters): sneaking into a room of four, 'pclo' went
out first — casting ends the sneak, so the fight opened with a plain attack (and a weapon swap) instead of the
backstab, and the monsters got a round in first. Now: the backstab opens the fight, and the curse goes after it
lands — early in a round, with the attack put straight back after it. Not sneaking: the curse still goes first."""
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

st.char_class = "Ranger"; st.auto_combat = True; st.auto_nuke = False; st.auto_spells = False; st.attack_spells = []
st.max_off_casts = 0; st.auto_preattack = True; st.pre_attack_spell = "wind"; st.pre_attack_min_mobs = 4
st.spell_round_secs = 4.5; st.bs_attacks = True; st.bs_cmd = "bs {target}"; st.bs_max_mobs = 0
st.backstab_weapon = ""; st.attack_cmd = "a {target}"
g.level = 52; g.max_ma = 110; g.ma = 110; g.max_hp = 695; g.hp = 695
bear = w.monster_names["cave bear"]
early = [True]
b.early_in_round = lambda: early[0]
s.clock.left = lambda now=None: (4.0, 0.8)          # a round beat is known


def room(n):
    mobs = [("cave bear", bear)] * n
    g.view = RoomView("Somewhere", {"N"}, list(mobs), [], [], time.time()); g.view_seq += 1
    return mobs


def fresh():
    b._pre_done, b._pre_tries, b._pre_sent, b._pre_after_bs = False, 0, 0.0, 0
    b._melee_on, b._attack_cmd, b._last_spell = False, None, None
    b._bs_try = b._bs_wait = b._bs_back = None
    b._cool.clear(); g.in_combat = False; b._attack_sent_at = 0


def go(mobs):
    sent.clear(); b._cool.clear(); b._attack_sent_at = 0
    b._last_spell_at = 0
    b.fight(mobs)
    return list(sent)


def spell(c):
    return any(x.split()[0] == "wind" for x in c)


# sneaking into four monsters: the backstab first, no curse
fresh(); mobs = room(4); g.sneaking = True
c = go(mobs)
check(f"sneaking: opens with the backstab, not the curse ({c})", c and c[0] == "bs cave bear" and not spell(c))
g.sneaking = False; g.in_combat = True                 # *Combat Engaged*
c = go(mobs)
check(f"backstab still to land: nothing else ({c})", c == [])
b.note_line("You surprise loose an arrow and strike cave bear for 480 damage!")
early[0] = False
c = go(mobs)
check(f"landed, but late in the round: curse waits ({c})", not spell(c))
early[0] = True
c = go(mobs)
check(f"landed, early in the round: curse, then the attack back on at once ({c})",
      c[:2] == ["wind", "a cave bear"])
b.note_line("You cast black wind!")
c = go(mobs)
check(f"once a fight: not again ({c})", not spell(c))

# one under the threshold after the backstab killed one: no curse
fresh(); mobs = room(4); g.sneaking = True
go(mobs)
g.sneaking = False; g.in_combat = True
b.note_line("You surprise loose an arrow and strike cave bear for 480 damage!")
c = go(room(3))
check(f"three left after the backstab: no curse ({c})", not spell(c))

# not sneaking: the curse still opens the fight
fresh(); mobs = room(4); g.sneaking = False
c = go(mobs)
check(f"not sneaking: curse first ({c})", c and c[0] == "wind")

# backstabs off: the curse first even while sneaking
fresh(); st.bs_attacks = False; mobs = room(4); g.sneaking = True
c = go(mobs)
check(f"backstabs off, sneaking: curse first ({c})", c and c[0] == "wind")
st.bs_attacks = True; g.sneaking = False

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
