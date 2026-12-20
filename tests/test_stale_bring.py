"""12-19 (PVE, 12:30-12:32): the leader's loop step 'go fissure' left a 'bring the party through' wait behind. Dan
stopped, disbanded the party on purpose, used a token to Port Blackwater and started a Go to back to the loop — the
old wait woke up there: "'go fissure' broke the party — asked Buddy to come through" ('/Buddy @do go fissure' — he
went), then "didn't come through in 30 s" and a 377-step Go to through 15 dark lairs to fetch him.
A wait for the party at a portal ends when you disband on purpose, and when we've since moved on from where we
came through."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_stale_bring"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import Step

ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
FROM, FISSURE, GATE = (15, 1841), (15, 1837), (14, 10)


def make():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
    st.party_say_cmds = ["go fissure"]
    s = Session(st, world_path=DB); s._no_log_file = True
    sent, logs = [], []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): pass
    s.telnet = Tel(); s._entered = True
    s.log = lambda m, *a, **k: logs.append(m)
    s.bot.log = lambda m, *a, **k: logs.append(m)
    feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
    s.bot.x._own_party = True
    s.state.party = {"Miserable": {}, "Buddy": {}}
    return s, sent, logs, feed


def put(s, room, players=()):
    g = s.state
    g.set_room(room)
    g.view = RoomView((s.world.room(room).name if s.world.room(room) else "Room"), {"n", "s"}, [], [],
                      list(players), time.time())
    g.view_seq += 1


def through(s, sent):
    """The loop's 'go fissure' step: Buddy came along."""
    put(s, FROM, ["Buddy"])
    s.bot._bring_party(Step("", 0, "go fissure", room=FROM, dest=FISSURE), "go fissure")
    put(s, FISSURE, ["Buddy"])
    s.bot.tick()                                       # (a fight here: walk() doesn't run, the tick does)


# --- 1: the 12-19 trace — disband on purpose, token away, new Go to
s, sent, logs, feed = make()
through(s, sent)
check("a wait is set for 'go fissure'", s.bot._bring is not None)
s.send("disband party")                                # (Dan's Disband)
feed("Buddy is no longer following you.", "Your party has been disbanded.")
s.state.party = {}
put(s, GATE)                                           # 'use blackw'
s.bot._bring and s.bot._bring.__setitem__("t", time.time() - 55)
sent.clear()
held = s.bot._waiting_for_party_through(time.time())
check(f"after the disband nothing asks Buddy to come through ({sent})",
      not held and not any("@do go fissure" in x for x in sent))
check("…and the wait is gone", s.bot._bring is None)

# --- 2: no disband — the leader teleported/walked on a minute later: the old wait doesn't wake up at the gate
s, sent, logs, feed = make()
through(s, sent)
feed("Buddy is no longer following you.")
s.bot._bring["t"] = time.time() - 55
s.bot.x._party_broke_at = time.time() - 30
put(s, GATE)
sent.clear()
held = s.bot._waiting_for_party_through(time.time())
check(f"moved on from where we came through: no '@do go fissure' at the gate ({sent})",
      not held and not any("@do go fissure" in x for x in sent) and s.bot._bring is None)

# --- 3: still standing where we came through: the wait goes on as before
s, sent, logs, feed = make()
put(s, FROM, ["Buddy"])
s.bot._bring_party(Step("", 0, "go fissure", room=FROM, dest=FISSURE), "go fissure")
put(s, FISSURE)
s.bot.tick()
sent.clear()
held = s.bot._waiting_for_party_through(time.time())
check("at the landing without Buddy: still waiting for him", held and s.bot._bring is not None)
s.bot._bring["t"] = time.time() - 5
held = s.bot._waiting_for_party_through(time.time())
check("…a few seconds on, still waiting", held and s.bot._bring is not None)

# --- 4: a portal that drops us somewhere else than the map says (broke): wherever we land still counts
s, sent, logs, feed = make()
put(s, FROM, ["Buddy"])
s.bot._bring_party(Step("", 0, "go fissure", room=FROM, dest=FISSURE), "go fissure")
s.bot._bring["broke"] = True
put(s, GATE)                                           # (landed somewhere unexpected)
held = s.bot._waiting_for_party_through(time.time())
check("broke, landed somewhere unexpected: waits there for Buddy", held and s.bot._bring is not None)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
