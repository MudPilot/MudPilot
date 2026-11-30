"""2026-11-29 spam hunt: commands MudPilot sent over and over that didn't work.
#1 Revolution (druid) sent 'flux' (a mage spell) ~6 times an hour forever: a bless whose spell isn't in the game's spell
   list isn't sent, and a no-effect skip that runs out and fails again is skipped again at once (twice as long).
#4 "You cannot do that right now!" ('climb out' in the Dark Pit) is a move failure + a can't-act wait, not a 10 s time-out.
#3 Gear modes' Combat swap after *Combat Engaged* turns the attack off: it's put straight back."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Line, Style
from mudpilot.gamestate import GameState, MOVE_FAIL_RE, CANT_ACT_RE
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
sent = []
b.send = lambda c, *a, **k: sent.append(c)
logs = []
b.log = lambda m, *a, **k: logs.append(m)

# ---------------------------------------------------------------- #1a: not a spell this character has
st.buffs = [{"cast": "flux", "name": "Mana flux", "ability": "145", "op": ">=", "value": 100, "enabled": True},
            {"cast": "ntap", "name": "Nature tap", "enabled": True},
            {"cast": "use crozier", "name": "Crozier", "enabled": True},
            {"cast": "c flux", "name": "Flux (cast form)", "enabled": True}]
st.abil_check_cmd = ""
st.bless_st_timers = False
gs.in_combat, gs.resting = False, False
gs.max_ma, gs.ma = 100, 100
b.buff_status = lambda bb: (True, "+95 (want >= +100)")
b.may_cast = lambda: True
b._item_bless_waiting = lambda bb: False
gs.known_spells = None
check("before the spell list is read: nothing is ruled out", not b._not_my_spell(st.buffs[0]))
gs.known_spells = ["ntap", "bles", "lhea"]          # a druid's list: no flux
check("flux on a druid: not his spell", b._not_my_spell(st.buffs[0]))
check("'c flux' on a druid: not his spell", b._not_my_spell(st.buffs[3]))
check("ntap: his spell", not b._not_my_spell(st.buffs[1]))
check("'use crozier' (an item): never ruled out", not b._not_my_spell(st.buffs[2]))
check("a command that isn't a spell short ('sneak'): never ruled out",
      not b._not_my_spell({"cast": "sneak"}))
check("an equip-then-cast rule: never ruled out",
      not b._not_my_spell({"cast": "flux", "equip_cmd": "wield crozier"}))
for _ in range(5):
    b._buff_cast.clear()
    b.buffs_tick([], False)
check(f"flux / c flux never sent ({sent})", "flux" not in sent and "c flux" not in sent)
check(f"ntap is still sent ({sent})", "ntap" in sent)
check(f"note says why ({b.buff_note.get('flux')})", "not a spell" in (b.buff_note.get("flux") or ""))
check("logged once", sum("isn't in this character's spell list" in m and "'flux'" in m for m in logs) == 1)
gs.known_spells = ["ntap", "flux"]
check("once it's in the list it goes out again", not b._not_my_spell(st.buffs[0]))

# ---------------------------------------------------------------- #1b: the no-effect skip doesn't start over
gs.known_spells = None
logs.clear()
b._buff_cast.clear()
for _ in range(3):
    b._buff_cast["flux"] = time.time()
    b.note_line("Your command had no effect.")
nx = b._buff_noeffect["flux"]
check(f"3 no-effects: skipped 10 min ({nx})", nx[0] == 3 and nx[2] == 600)
b._buff_noeffect["flux"] = (nx[0], nx[1] - 660, nx[2])        # 11 minutes go by: the skip has run out
b._buff_cast["flux"] = time.time()
b.note_line("Your command had no effect.")
nx = b._buff_noeffect["flux"]
check(f"one more after the skip: skipped again at once, 20 min ({nx})", nx[0] >= 3 and nx[2] == 1200)
sent.clear(); st.buffs = [st.buffs[0]]; b._buff_cast.clear()
b.buffs_tick([], False)
check(f"…and it isn't sent ({sent})", "flux" not in sent)
check("…note says skipped", "skipped" in (b.buff_note.get("flux") or ""))
for want in (2400, 4800, 7200, 7200):
    nx = b._buff_noeffect["flux"]
    b._buff_noeffect["flux"] = (nx[0], nx[1] - nx[2] - 60, nx[2])
    b._buff_cast["flux"] = time.time()
    b.note_line("Your command had no effect.")
check(f"doubles each time, capped at 2 h ({b._buff_noeffect['flux']})", b._buff_noeffect["flux"][2] == 7200)
b._buff_noeffect["flux"] = (5, time.time() - 7200 - 400, 7200)      # long after: a fresh start (a knockdown)
b._buff_cast["flux"] = time.time()
b.note_line("Your command had no effect.")
check(f"long after the skip: counts from 1 again ({b._buff_noeffect['flux']})", b._buff_noeffect["flux"][:1] == (1,))
b._buff_noeffect["ntap"] = (1, time.time() - 300)                    # the old 2-tuple shape still reads
b._buff_cast.clear(); b._buff_cast["ntap"] = time.time()
b.note_line("Your command had no effect.")
check("a single old one doesn't add up", b._buff_noeffect["ntap"][0] == 1)

# ---------------------------------------------------------------- #4: "You cannot do that right now!"
def L(text):
    ln = Line([(text, Style())]); ln.fresh = True
    return ln
t = "You cannot do that right now!"
check("MOVE_FAIL_RE knows it", MOVE_FAIL_RE.search(t))
check("CANT_ACT_RE knows it", CANT_ACT_RE.search(t))
check("someone else's chat isn't ours", not CANT_ACT_RE.search('Bob says "You cannot do that right now!"'))
g2 = GameState(s.world)
g2.pending.append(("move", "climb out", []))
g2.need_refresh = False
g2.feed_line(L(t))
check("'climb out' refused: the move failed at once", g2.move_failed == 1 and not any(e[0] == "move" for e in g2.pending))
check("…a can't-act wait, not a wall", time.time() - g2.cant_act_at < 2)
check("…and a look, so the fight sees what's on us", g2.need_refresh)

# ---------------------------------------------------------------- #3: Combat gear re-arms the attack
gsent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): gsent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b.send = lambda c, *a, **k: gsent.append(c)
g = s.gearmodes
st.gear_modes_on = True
st.auto_combat = True
st.gear_modes = {"base": {"Feet": "swamp boots"}, "combat": {"Feet": "simple sandals"}}
gs.carrying = "swamp boots (Feet), simple sandals"
gs.in_combat = True
b.paused = False
b._attack_cmd = ("come large copsewight", time.time())
b._cool["cast"] = 99
g._sent_at = 0; g.tick(); g._since -= 5; g.tick()
check(f"combat swap went out ({gsent})", "wear simple sandals" in gsent)
check("attack re-sent after the swap",
      "come large copsewight" in gsent and gsent.index("come large copsewight") > gsent.index("wear simple sandals"))
check("cast cool-down cleared", b._cool["cast"] == 0)
gsent.clear()
b._attack_cmd = ("come large copsewight", time.time() - 120)          # an old attack: not ours to repeat
gs.carrying = "swamp boots (Feet), simple sandals"
g._applied = None; g._sent_at = 0; g.tick(); g._since -= 5; g.tick()
check(f"an attack over a minute old isn't re-sent ({gsent})", "come large copsewight" not in gsent)
gsent.clear()
gs.in_combat = False
b._attack_cmd = ("come large copsewight", time.time())
g._applied = None; g._sent_at = 0; g.tick(); g._since -= 5; g.tick()
check(f"Base gear out of a fight: no attack ({gsent})", "come large copsewight" not in gsent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
