"""Hunt 12-20 (party_sim_paradigm, Paradigm party sim): Revolution was blind when the party took 'jump plank' off the
Ancient Galleon (17/1005), which drops you anywhere on Crystal Lake. Blind, the tracker took the map's landing room
(17/1124) and kept it: blindness wore off and nothing looked, and for two minutes every @where said "Crystal Lake,
Near Docks - map 17 room 1124; exits: unknown" — the leader walked there four times, never found him, and stopped.
 - @where from a room we can't see ('(blind)' / '(dark)') asks the board's room number first, like a look-alike room;
 - when blindness wears off and the room is still '(blind)', look."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_blind_where"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView

ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
LANDING = (17, 1124)


def make(locate="pro"):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"; st.locate_cmd = locate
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
    return s, sent, logs


def view(s, room, name):
    g = s.state
    g.set_room(room)
    g.view = RoomView(name, None, [], [], [], time.time())
    g.view_seq += 1


# --- @where while blind: the board's room number first
s, sent, logs = make()
view(s, LANDING, "(blind)")
ans = s.remote.c_where("Miserable", "")
check(f"blind: @where asks 'pro' before answering ({ans!r}, {sent})", ans is None and "pro" in sent)
# …dark too
s, sent, logs = make()
view(s, LANDING, "(dark)")
ans = s.remote.c_where("Miserable", "")
check(f"dark: @where asks 'pro' before answering ({ans!r}, {sent})", ans is None and "pro" in sent)
# a room we can see (not a look-alike): answered straight away, as before
s, sent, logs = make()
view(s, LANDING, "Crystal Lake, Near Docks")
ans = s.remote.c_where("Miserable", "")
check(f"lit room: answered at once ({ans!r})", ans and "room 1124" in ans and "pro" not in sent)
# a board with no 'pro' (stock): still answers (Paradigm extras stay optional)
s, sent, logs = make(locate="")
view(s, LANDING, "(blind)")
ans = s.remote.c_where("Miserable", "")
check(f"no 'pro' on this board: answers anyway ({ans!r})", ans and "room 1124" in ans)

# --- blindness wears off with the room still '(blind)': look
s, sent, logs = make()
view(s, LANDING, "(blind)")
mr = s.msgrules
mr.conditions["blind"] = {"rule": "blinding light", "t": time.time()}
s.bot.x.ailments["blind"] = time.time()
sent.clear()
mr._clear("blind", "wore off")
check(f"blind gone: looked ({sent})", "" in sent)
s, sent, logs = make()
view(s, LANDING, "Crystal Lake, Near Docks")
mr = s.msgrules
mr.conditions["blind"] = {"rule": "blinding light", "t": time.time()}
s.bot.x.ailments["blind"] = time.time()
sent.clear()
mr._clear("blind", "wore off")
check(f"blind gone, room already showing: no extra look ({sent})", "" not in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
