"""2026-12-06 bug hunt (rest_heal): Sneak by and sitting down.
1. A rest / meditate between Sneak by steps (mostly 'waiting on the party') went out in rooms with the monsters it was
   sneaking past — sitting down breaks the sneak, so the fight it was skipping started anyway (party Miserable, 12-05/06:
   74 in 28 h, 52 fights within 15 s; once beside ten crabs). Now no sitting down while Sneak by is passing monsters.
2. Sitting down ends a sneak, but the walker still thought it was sneaking and walked on unhidden (261 of 270 moves after
   a rest/meditate arrived without "Sneaking..."). Now 'rest' / 'medi' (sent or "You are now resting/meditating.") clear
   it, so the walker sneaks again before the next step."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
s.log = lambda *a, **k: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.log = lambda *a, **k: None
b._held_now = lambda: False
st.auto_rest, st.use_meditate, st.meditate_cmd, st.rest_cmd = True, True, "medi", "rest"
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 70, 90, 40, 70
st.smart_rest = False; st.auto_regen_gear = False; st.safe_rest_steps = 0
st.auto_combat = True; st.sneak_by = True
g.max_hp, g.hp, g.max_ma, g.ma = 814, 814, 477, 145          # 30% mana: under 'rest below' 40
g.resting = False; g.in_combat = False
g.candidates = [(13, 507)]
crab = ("scorpion crab", {"name": "scorpion crab", "abils": {}, "exp": 5000, "hp": 300})
g.view = RoomView(name="Rugged Shoreline", exits={"E", "W"}, monsters=[crab], t=time.time())
b.walking = True

def tick_filter(mobs):
    """what Bot.tick does with the monster list: Sneak by filter, then note what it walked past"""
    pre = mobs
    out = b._sneak_by_filter(mobs, False)
    b._sneak_passing = (g.room, g.view_seq) if (pre and not out) else None
    return out

# the tick line itself sets _sneak_passing (read it from the source so the test follows the real code)
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "automation.py"),
           encoding="utf-8").read()
check("Bot.tick notes the monsters Sneak by walks past", "self._sneak_passing = (st.room, st.view_seq) if (pre_sneak and not mobs)" in src)

g.sneaking = True
mobs = tick_filter([crab])
check("sneaking past the crab: filtered out", mobs == [])
sent.clear(); b._cool.clear()
check("mana under 'rest below' beside the crab: no sitting down (walk on)", b.should_rest(mobs, False) is False)
check(f"…nothing sent ({sent})", not any(x in ("medi", "rest") for x in sent))
sent.clear(); b._cool.clear()
b.idle_regen(mobs)
check(f"waiting on the party beside the crab: no idle meditate ({sent})", not any(x in ("medi", "rest") for x in sent))
# own spell stood us up mid-meditate (the 0.8.225 'keep resting' block) — beside a crab it's still no
b._rest_begun = True; b._last_spell_at = time.time() - 1; g.ma = 246
sent.clear(); b._cool.clear()
check("own flux stood us up at 51% beside a crab: not sitting back down there", b.should_rest(mobs, False) is False)
b._rest_begun = False
# the crab gone (next room, empty): rests as before
g.view = RoomView(name="Rugged Shoreline", exits={"E", "W"}, monsters=[], t=time.time())
g.ma = 145
mobs = tick_filter([])
sent.clear(); b._cool.clear()
check("no monsters here: rests as before", b.should_rest(mobs, False) is True and "medi" in sent)
# Sneak by off: a fight, not a sneak — the filter passes monsters through, the rule never fires
st.sneak_by = False
g.view = RoomView(name="Rugged Shoreline", exits={"E", "W"}, monsters=[crab], t=time.time())
mobs = tick_filter([crab])
check("Sneak by off: crab kept for the fight, nothing noted", mobs == [crab] and not b._sneak_passing_here())
st.sneak_by = True

# 2. sitting down ends the sneak
g.sneaking = True
sent.clear()
s.send("medi")
check(f"'medi' sent: no longer sneaking ({sent})", "medi" in sent and g.sneaking is False)
g.sneaking = True
s.send("rest")
check("'rest' sent: no longer sneaking", g.sneaking is False)
g.sneaking = True
s.send("e")
check("a move doesn't clear it", g.sneaking is True)
g._scan_status_lines("[HP=814/MA=472]:You are now meditating.")
check("\"You are now meditating.\" (typed by hand too): no longer sneaking", g.sneaking is False)
g.sneaking = True
g._scan_status_lines("You are now resting.")
check("\"You are now resting.\": no longer sneaking", g.sneaking is False)
g._scan_status_lines("Attempting to sneak...")
check("…and 'sn' sneaks again", g.sneaking is True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
