"""Hunt 2026-12-06 walk_fights: attack last mustn't re-send an old attack once we've walked on, or once that fight
ended in a kill (party traces 12-04..06: 'magm scorpion crab' re-sent after the step → "You don't see …" or a fight
started in the next room that Sneak by was walking past; after a kill the re-send and fight()'s own cast toggled
*Combat Off* / *Engaged*)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style

st = config.Settings(); st.save = lambda: None
st.my_name = "Tester"; st.auto_heal = False; st.party_heal = False; st.auto_spells = False
st.attack_last = True; st.auto_combat = True; st.min_mobs = 1
s = Session(st)
sent = []
class FakeTel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = FakeTel(); s._want_connected = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

b, g = s.bot, s.state
g.max_hp, g.hp, g.max_ma, g.ma = 600, 600, 300, 300
g.party = {"Tester": {"hp": 100, "t": time.time()}, "Lyra": {"hp": 100, "t": time.time()}}
feed("[HP=600/MA=300]:Town Gates", "Also here: giant rat.", "Obvious exits: north, south")
g.candidates = [(1, 1)]                              # (a known room, whatever the test map calls Town Gates)
b.tick()                                            # (notes the room and when we got here)


def fresh(age=2.0):
    b._attack_cmd = ("a giant rat", time.time() - age)
    b._al_answered = set(); b._al_times = []; b._al_pending = None
    b._kill_at = 0; g.pending.clear(); g.in_combat = True
    b._room_at = (g.room, time.time() - 10)
    sent.clear()


# 1. the plain case still works: a member joins our fight → we attack again
fresh(); feed("Lyra moves to attack giant rat.")
check(f"member joins our fight: attack re-sent ({sent})", "a giant rat" in sent)

# 2. we've sent the next step (the member's fighting in the room behind): no re-send
fresh(); g.pending.append(("move", "n", time.time()))
feed("Lyra moves to attack giant rat.")
check(f"a move pending: no re-send into the next room ({sent})", "a giant rat" not in sent)

# 3. we've arrived in another room since the attack
fresh(); b._room_at = (g.room, time.time() - 0.5)
feed("Lyra moves to attack giant rat.")
check(f"room changed since our attack: no re-send ({sent})", "a giant rat" not in sent)

# 3b. the next room has just been shown (st.room moved on, the tick hasn't noted it yet)
fresh(); b._room_at = ((1, 2), time.time() - 10)
feed("Lyra moves to attack giant rat.")
check(f"new room shown, not yet ticked: no re-send ({sent})", "a giant rat" not in sent)

# 4. our fight ended in a kill (Combat Off): the member starting the next one doesn't re-send the old attack —
#    fight() picks the next one straight away
fresh(); g.in_combat = False; b._kill_at = time.time() - 0.8; b._cool["cast"] = time.time()
feed("Lyra moves to attack giant rat.")
check(f"after a kill: old attack not re-sent ({sent})", "a giant rat" not in sent)
check("…and fight() may cast at once", b._cool.get("cast", 0) == 0)

# 5. a kill by someone else while our own target still fights on (in combat): still answered
fresh(); b._kill_at = time.time() - 0.8
feed("Lyra moves to attack giant rat.")
check(f"other monster killed, ours still fighting: attack re-sent ({sent})", "a giant rat" in sent)

# 6. the opener-pending re-send (tick) obeys the same: moved on meanwhile → dropped
fresh(age=1.6); b._al_pending = ("Lyra", b._attack_cmd[1]); g.pending.append(("move", "n", time.time()))
b._al_pending_tick(time.time())
check(f"pending re-send after we stepped on: dropped ({sent})", "a giant rat" not in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
