"""Dan, 2026-12-28 (Omni): Tank teleported away in a pitch-black plane and kept answering @where with the room it had
left; the leader looked three times, stopped, and the party sat 14 h. Last ditch on a realm with goto's: the whole
party 'sys goto sil' (the lost one by '@do'), regroup where it lands, then carry on. No goto's: stop as before."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def mk(gotos):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.party_comeback = True
    st.sys_gotos = gotos; st.sys_goto_cmds = "khaz, sil, rhud"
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
    b, g, cb = s.bot, s.state, s.comeback
    real_stop = b.stop
    b.stop = lambda why="Stopped": (stops.append(why), real_stop(why))
    cb.leading = lambda: True
    g.candidates = [(7, 1008)]
    g.view = RoomView("Luxurious Room", {"NE"}, [], [], [], time.time()); g.view_seq += 1
    g.party = {"Miserable": {"t": 1}, "Tommy": {"t": 1}}
    cb.fetch = {"name": "Tank", "phase": "invited", "room": (7, 1008), "back": None, "t": time.time() - 30,
                "tries": cb.REFIND_TRIES}
    cb.missing = {"Tank": {"t": time.time() - 300, "why": "left behind"}}
    b.walking = False
    return s, b, g, cb, sent, stops, logs


s, b, g, cb, sent, stops, logs = mk(True)
cb.tick()
check(f"gave up looking: Tank told to sys goto sil ({sent})", "/Tank @do sys goto sil" in sent)
check(f"...and we go too ({sent})", "sys goto sil" in sent)
check(f"...not stopped yet ({stops})", not any("lost Tank" in x for x in stops))
check("...waiting in the sysg phase", cb.fetch and cb.fetch["phase"] == "sysg")
sent.clear(); cb.tick()
check(f"no second sys goto while waiting ({sent})", "sys goto sil" not in sent)
g.party = {"Miserable": {"t": 1}, "Tommy": {"t": 1}, "Tank": {"t": time.time() + 1}}
cb.tick()
check(f"Tank back in the party: done ({[l for l in logs if 'sys goto' in l][-1:]})",
      cb.fetch is None and any("back after the sys goto" in l for l in logs))

# never turned up: after the wait, stop as before
s, b, g, cb, sent, stops, logs = mk(True)
cb.tick()
cb.fetch["t"] -= cb.SYSG_WAIT + 1
cb.tick()
check(f"no show after the sys goto: stopped ({stops})", any("not even a sys goto" in x for x in stops))

# no goto's on this realm: the old stop
s, b, g, cb, sent, stops, logs = mk(False)
cb.tick()
check(f"no goto's: no sys goto ({sent})", not any("sys goto" in x for x in sent))
check(f"...stopped and waiting ({stops})", any("never turned up" in x for x in stops))
print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
