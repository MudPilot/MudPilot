"""Dan, 12-08: Settings → Combat → 'Show my damage at the end of each round' — a '» Round: …' line on the screen
half a second after each round's lines, once per round; off by default."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
shown = []
s.on_line = lambda segs: shown.append("".join(t for t, _ in segs))
cl = s.combatlog

check("off by default", st.show_round_damage is False)
for ln in ("You slash the orc for 120 damage!", "You critically slash the orc for 300 damage!",
           "You swing at the orc, but miss!", "The orc smashes you for 40 damage!"):
    cl.feed_line(ln)
now = time.time()
check("not yet: the round may still be coming in", cl.round_note(now) is None)
note = cl.round_note(now + 0.6)
check(f"the round's line ({note})", note.startswith("» Round: 420 damage · 2 hits (1 crit), 1 miss · took 40 · 420"))
check("only once a round", cl.round_note(now + 1.0) is None)

# a round where only the monster swings: not shown
cl._close_round()
cl.feed_line("The orc smashes you for 25 damage!")
check("monster-only round: nothing", cl.round_note(time.time() + 0.6) is None)

# through the session: off = nothing, on = the line on the screen
cl._close_round()
cl.feed_line("Your magma blast strikes the orc for 64 damage!")
cl._round["last"] -= 1
s._round_note(time.time()) if st.show_round_damage else None
check("setting off: no line", not shown)
st.show_round_damage = True
s._round_note(time.time())
check(f"setting on: the line scrolls on the screen ({shown})", len(shown) == 1 and
      shown[0].startswith("» Round: 64 damage · 1 hit · 484"))
# (a player's ask, 12-14) the whole fight's total, of the monster's HP when MME knows it, the party's hits too
from mudpilot.gamestate import RoomView
w = s.world
rec = w.identify_monster("cave bear") or next(r for r in w.monsters.values() if int(r.get("hp") or 0) > 100)
nm = rec["name"]; hp = int(rec["hp"])
s.state.party = {"Tester": {}, "Tommy": {}}
s.state.view = RoomView("Cave", {"N"}, [(nm, rec)], [], [], time.time())
cl.fight_dmg.clear(); cl.fight_party.clear(); cl._close_round(); cl.round_note(time.time() + 5)
cl.feed_line(f"You slash the {nm.lower()} for 100 damage!")
cl.feed_line(f"Tommy punches {nm.lower()} for 14 damage!")
cl.feed_line(f"Tommy critically punches {nm.lower()} for 60 damage!")
cl.feed_line("Tommy punches you for 5 damage!")
cl.feed_line("Bob punches " + nm.lower() + " for 999 damage!")
note = cl.round_note(time.time() + 0.6)
pct = round(100 * 174 / hp)
check(f"total with the party's hits and the HP share ({note})",
      note.endswith(f" · 174 / {hp:,} ({min(100, pct)}%) total to {nm} (yours 100)"))
cl._close_round()
cl.feed_line(f"You slash the {nm.lower()} for 50 damage!")
note = cl.round_note(time.time() + 0.6)
check(f"…adds up over rounds ({note})", f" · 224 / {hp:,}" in note)
cl._close_round()
cl.feed_line(f"You slash the {nm.lower()} for 70 damage!")
cl.on_exp(500)                                   # it died
note = cl.round_note(time.time() + 0.6)
check(f"the killing round still shows its total, as dead ({note})", " · 294 total to " in (note or "") and "dead" in note)
cl._close_round()
# (player report 12-25) a fresh one of the same name, first round all misses: no total carried over from the dead one
cl.feed_line(f"You swing at the {nm.lower()}, but miss!")
note = cl.round_note(time.time() + 0.6)
check(f"a fresh one, all misses: the dead one's total isn't shown ({note})", "294" not in (note or "") and "total" not in (note or ""))
cl._close_round()
cl.feed_line(f"You slash the {nm.lower()} for 30 damage!")
note = cl.round_note(time.time() + 0.6)
check(f"a fresh one starts again ({note})", f" · 30 / {hp:,}" in note and "yours" not in note)
s.state.party = {}
cl._close_round(); cl.fight_dmg.clear(); cl.fight_party.clear()
cl.feed_line(f"Tommy punches {nm.lower()} for 14 damage!")
check("not in a party: a named hit isn't counted", not cl.fight_party)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
