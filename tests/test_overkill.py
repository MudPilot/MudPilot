"""Grimor (12-02) feature request, Dan OK'd: "a target mob hp overkill threshold to switch to melee". Settings →
Attack spells → "Nearly dead monster: finish with [off / cheaper / melee] under [25]% HP left". HP left = the monster's
MME HP minus the damage we've done to it (combatlog.hp_left); cleared on a kill or when it's gone from the room."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
w, b, g, cl = s.world, s.bot, s.state, s.combatlog
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st.char_class = "Cleric"; st.auto_combat = True; st.auto_spells = False; st.attack_spells = ["sbol", "harm"]
st.spell_efficiency = False; st.max_off_casts = 0; st.spell_min_pct = 0
st.char_level = 20; g.level = 20; g.max_ma = 200; g.ma = 200; g.max_hp = 200; g.hp = 200
g.known_spells = st.known_spells = ["sbol", "harm"]
bear = w.monster_names["cave bear"]
mobs = [("cave bear", bear)]
g.view = RoomView("Somewhere", {"N"}, list(mobs), [], [], time.time()); g.view_seq += 1


def fresh(mode, pct=25):
    st.overkill_mode, st.overkill_pct = mode, pct
    cl.fight_dmg.clear()
    b._last_spell, b._cast_target, b._cast_sent_at, b._melee_on, b._attack_cmd = None, None, 0, False, None
    b._cool.clear(); g.in_combat = False


def go():
    sent.clear(); b._cool.clear(); b.fight(mobs)
    return list(sent)


def hit(n):
    cl.feed_line(f"Your sunbolt strikes cave bear for {n} damage!")


rows = s.spellbook.evaluate(["sbol", "harm"], bear, 20, 0, 0)
harm_eff = next(r[2] for r in rows if r[0]["Short"] == "harm")
check(f"setup: sunbolt is the normal pick, harm the cheap one (harm ~{harm_eff}/round)",
      rows[0][0]["Short"] == "sbol" and harm_eff > 0)

# off: unchanged
fresh("off")
c = go(); check(f"off: opens with sunbolt ({c})", any(x.startswith("sbol") for x in c))
g.in_combat = True; hit(40)
c = go(); check(f"off: nearly dead, nothing changes ({c})", not any(x.startswith(("harm", "a ")) for x in c))

# melee
fresh("melee")
c = go(); check(f"melee: full HP, casts ({c})", any(x.startswith("sbol") for x in c))
g.in_combat = True; hit(30)
check(f"hp_left after 30 of 50: {cl.hp_left(bear)}", cl.hp_left(bear) == 20)
c = go(); check(f"melee: 40% left (over 25%), keeps casting ({c})", not any(x.startswith("a ") for x in c))
hit(10)
c = go(); check(f"melee: 20% left → swings ({c})", "a cave bear" in c)

# cheaper
fresh("cheaper")
c = go(); check(f"cheaper: opens with sunbolt ({c})", any(x.startswith("sbol") for x in c))
g.in_combat = True; hit(40)
c = go(); check(f"cheaper: 10 HP left (20%) → harm, the cheapest that still kills it ({c})", any(x.startswith("harm") for x in c))
# 12-25 report: the next ticks flipped back to sunbolt and to harm again, every tick (~250 'Switching spell' lines a second)
harm_no = w.spells_by_short["harm"]["Number"] if hasattr(w, "spells_by_short") else b._last_spell
picks = []
for _ in range(6):
    go(); picks.append(b._last_spell)
check(f"cheaper: stays on harm tick after tick, no flipping back to sunbolt ({picks})", set(picks) == {harm_no})
# too much left for the cheap spell to kill in a round: keep the big one
fresh("cheaper", 100)
c = go(); g.in_combat = True
hit(5)
c = go(); check(f"cheaper: 45 HP left, harm can't kill it this round → no switch ({c})",
                not any(x.startswith("harm") for x in c))

# a kill clears it; a monster gone from the room clears it
hit(40); cl.on_exp(30)
check("kill clears the damage tally", cl.hp_left(bear) is None)
hit(40); g.view = RoomView("Somewhere", {"N"}, [], [], [], time.time()); cl.on_room(g)
check("monster gone from the room clears it", cl.hp_left(bear) is None)
g.view = RoomView("Somewhere", {"N"}, list(mobs), [], [], time.time())

# two monsters: not used (area spells / which one is hurt)
fresh("melee"); g.in_combat = True; hit(45)
two = mobs + [("cave bear", bear)]
sent.clear(); b._cool.clear(); b.fight(two)
check(f"two monsters here: no overkill melee ({sent})", "a cave bear" not in sent)

# a boss: not used
fresh("melee"); g.in_combat = True; hit(45)
boss = dict(bear, boss=True)
sent.clear(); b._cool.clear(); b.fight([("cave bear", boss)])
check(f"a boss: no overkill melee ({sent})", "a cave bear" not in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
