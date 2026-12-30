"""Dan, 2026-12-29 (Omni, after the lady of the dark): '@party sys goto sil' went for everyone, but the landing was
pitch black. "The room is pitch black - you can't see anything" read as the sys goto failing ("you can't"), so the
leader tried 'sys goto new' (which went, to another town) and the party ended up scattered for 50 minutes.
 - a dark line after a sys goto = landed where it goes (placed there), never a failure
 - a refused sys goto ("{command invalid or not allowed}") is a failure, and isn't placed
 - Dan: "unless the party member is offline [MudPilot] should never leave one behind. Worst case … @everybody to
   sys goto sil and regroup": anyone online out of the party 5 min → everyone sys goto's, regroup there."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_darksys_"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.tokens import router
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def mk():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.party_comeback = True
    st.sys_gotos = True; st.sys_goto_cmds = "sil, new"
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    sent, stops, logs = [], [], []
    s.send = lambda c, from_bot=False: sent.append(c)
    s.on_alert = lambda m: None
    s.log = lambda m, *a, **k: logs.append(m)
    class Tel:
        connected = False
        def send_line(self, x): pass
        def close(self): pass
    s.telnet = Tel()
    b, g = s.bot, s.state
    b.log = lambda m, *a, **k: logs.append(m)
    real_stop = b.stop
    b.stop = lambda why="Stopped": (stops.append(why), real_stop(why))
    return s, b, g, sent, stops, logs


s, b, g, sent, stops, logs = mk()
w = s.world
rooms = [k for k in list(w.rooms)[:400] if w.room(k)]
start, dest = rooms[10], rooms[200]
r = router(b)
r._sys_loaded, r._sys_healed = {"sil": tuple(dest)}, True
r._sys_save = lambda: None

# ---- dark landing = placed at the landing, no failure
g.candidates = [tuple(start)]
g.view = RoomView("(dark)", None, t=time.time()); g.view_seq += 1
r.sent = {"num": "sys:sil", "room": tuple(start), "t": time.time(), "retries": 0, "retry": False, "seq": g.view_seq}
b.note_line("sys goto sil")
b.note_line("The room is pitch black - you can't see anything")
check(f"dark after 'sys goto sil': placed at the landing ({g.room} == {dest})", g.room and tuple(g.room) == tuple(dest))
check(f"...not called a failure ({[l for l in logs if 'didn' in l]})", not any("didn't work" in l for l in logs))
check("...sil not marked failed", "sys:sil" not in r.failed)

# ---- a refused one: not placed, and it fails
logs.clear()
g.candidates = [tuple(start)]
r.sent = {"num": "sys:sil", "room": tuple(start), "t": time.time(), "retries": 0, "retry": False, "seq": g.view_seq}
b.note_line("sys goto sil")
b.note_line('Locked says (to you) "{command invalid or not allowed}"')
b.note_line("The room is pitch black - you can't see anything")
check(f"refused: still where we were ({g.room})", g.room and tuple(g.room) == tuple(start))
check(f"...and it counts as not working ({logs})", any("didn't work" in l for l in logs))

# ---- an older look's dark answer, then the refusal: put back
r.failed.clear(); logs.clear()
g.candidates = [tuple(start)]
r.sent = None
b.note_line("sys goto sil")
b.note_line("The room is pitch black - you can't see anything")
b.note_line('Locked says (to you) "{command invalid or not allowed}"')
check(f"dark line then a refusal: back at the start ({g.room})", g.room and tuple(g.room) == tuple(start))

# ---- regroup: two members out of the party 5 min (online) → everyone sys goto's
s, b, g, sent, stops, logs = mk()
cb = s.comeback
cb.leading = lambda: True
g.candidates = [tuple(start)]
g.view = RoomView("(dark)", None, t=time.time()); g.view_seq += 1
g.party = {"Miserable": {"t": 1}, "Dimebag": {"t": 1}}
b.walking = False
cb.fetch = None
cb.missing = {"Tank": {"t": time.time() - 310, "why": "left behind"},
              "Tommy": {"t": time.time() - 305, "why": "left behind"}}
cb.tick()
check(f"5 min apart: Tank told to sys goto sil ({sent})", "/Tank @do sys goto sil" in sent)
check(f"...Tommy too ({sent})", "/Tommy @do sys goto sil" in sent)
check(f"...and we go ({sent})", "sys goto sil" in sent)
check("...waiting in the sysg phase", cb.fetch and cb.fetch["phase"] == "sysg")
check(f"...no invites the moment we go ({sent})", "invite Tank" not in sent)
sent.clear(); cb.fetch["sysg_inv"] -= 16; cb.tick()
check(f"invites go out while waiting ({sent})", "invite Tank" in sent and "invite Tommy" in sent)
check(f"...no second sys goto ({sent})", "sys goto sil" not in sent)
g.party = {"Miserable": {"t": 1}, "Dimebag": {"t": 1}, "Tank": {"t": time.time() + 1}}
sent.clear(); cb.fetch["sysg_do"]["Tommy"] -= 50; cb.tick()
check(f"Tank back, Tommy still out: still waiting ({cb.fetch and cb.fetch.get('names')})",
      cb.fetch and cb.fetch.get("names") == ["Tommy"])
check(f"...Tommy told again after 45 s ({sent})", "/Tommy @do sys goto sil" in sent)
g.party["Tommy"] = {"t": time.time() + 1}
cb.tick()
check(f"everyone back: done ({logs[-1:]})", cb.fetch is None and any("everyone's back" in l for l in logs))

# ---- offline (dropped line) or only 2 min out: no regroup
s, b, g, sent, stops, logs = mk()
cb = s.comeback
cb.leading = lambda: True
g.candidates = [tuple(start)]
g.party = {"Miserable": {"t": 1}}
b.walking = False
cb.fetch = None
cb.missing = {"Tank": {"t": time.time() - 900, "why": "dropped"},
              "Tommy": {"t": time.time() - 120, "why": "left behind"}}
cb.tick()
check(f"offline / only 2 min: no sys goto ({sent})", not any("sys goto" in x for x in sent))

print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
