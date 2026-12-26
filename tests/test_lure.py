"""12-24 (Dan): luring — more monsters than 'Lure when mobs >': wait for a round to go off, attack one with the plain
attack, step back the way we came, fight what follows there, walk back in. Nothing follows twice → fight as usual."""
import os, sys, time, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.lure_above = 2; st.auto_combat = True; st.attack_cmd = "smash {target}"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b = s.bot
sent = []
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda *a, **k: None
w = s.world
A, B = (15, 2074), (15, 2075)            # 2074 N → 2075, 2075 S → 2074
b.walking, b.path = True, types.SimpleNamespace(steps=[])
s.state.candidates, s.state.history = [B], [A, B]
s.state.party = {}
s.state.in_combat = False
s.state.view = types.SimpleNamespace(exits=["S", "NE"], monsters=[], t=time.time(), items=[], players=[])
dr = {"name": "adolescent white dragon", "num": 979}
three = [("adolescent white dragon", dr)] * 3
b._room_at = (B, time.time())
check("two here (not above 2): no lure", b._lure_tick(three[:2], False) is False and b._lure is None)
s.clock.left = lambda now=None: (1.0, 0.2)      # round about to go off
check("three here: waits for the round", b._lure_tick(three, False) is True and b._lure["phase"] == "wait" and not sent)
s.clock.left = lambda now=None: (4.0, 0.8)      # a round just went off
b._lure_tick(three, False)
check(f"just after a round: attack, then step back south ({sent})", sent[:1] and sent[0].startswith("smash") and sent[1:] == ["s"])
check("walk waits while luring", b.walk(three, True) is None and b._lure is not None)
s.state.candidates, s.state.history = [A], [A, B, A]
check("two followed: fight them here", b._lure_tick(three[:2], True) is False and b._lure["phase"] == "fight")
sent.clear()
s.state.max_hp, s.state.hp = 100, 100; st.rest_below_hp = 50; s.state.resting = False
b._lure_tick([], False)
check(f"fight over: back in north ({sent})", sent == ["n"] and b._lure["phase"] == "return")
s.state.candidates, s.state.history = [B], [A, B, A, B]
b._lure_tick(three, False)
check("back in the room: lure done", b._lure is None)
# nothing follows twice → stop luring that room
b._lure_none = 0
for i in range(2):
    s.state.candidates, s.state.history = [B], [A, B]
    b._room_at = (B, time.time())
    s.clock.left = lambda now=None: (4.0, 0.8)
    b._lure = None
    b._lure_tick(three, False)
    s.state.candidates = [A]
    b._lure["t"] -= 20
    b._lure_tick([], False)
    s.state.candidates = [B]
    b._lure_tick(three, False)
check("nothing followed twice: that room fought as usual", b._lure_tick(three, False) is False and b._lure is None)
# (Dan 12-25) its own number in a party: 2 solo, 6 in a party
b._lure_off = {}; b._lure = None; b._lure_none = 0
s.state.candidates, s.state.history = [B], [A, B]; b._room_at = (B, time.time())
s.state.party = {"Tester": {}, "Tommy": {}}
b.x.leading = lambda: True
st.lure_above, st.lure_above_party = 2, 6
check("party, three here (party number 6): no lure", b._lure_tick(three, False) is False and b._lure is None)
check("party, seven here: lures", b._lure_tick(three * 3, False) is True and b._lure is not None)
b._lure = None; st.lure_above_party = 0
check("party number 0: no luring in a party", b._lure_tick(three * 3, False) is False and b._lure is None)
s.state.party = {}
st.lure_above = 0
b._lure_off = {}
check("lure off: nothing", b._lure_tick(three, False) is False)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
