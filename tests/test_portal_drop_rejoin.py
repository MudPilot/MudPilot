"""Hunt 12-20 (party_sim_paradigm, Paradigm party sim, leader + 2 MudPilot followers):
1. Buddy's line dropped a second after the party went through 'go hole'. His "Buddy is no longer following you." came
   inside the portal's 5 s, so it was taken for the portal breaking the party and ignored; by his "Buddy just
   disconnected!!!" he wasn't in the party any more, so he wasn't noted as dropped either. He came back in one room
   away and asked @comeback every minute for four minutes — refused ("not allowed": not in the party) — while the
   leader stood at the Go to's end. Noted as dropped now, he is asked @where and fetched when he's back in."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_portal_drop_rejoin"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style

ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")


def make():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
    st.remote_players = {"Buddy": ["query", "location", "inventory", "invite", "move", "execute", "settings"]}
    st.trust_my_characters = False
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
    s.bot.x._own_party = True
    s.state.party = {"Miserable": {}, "Revolution": {}, "Buddy": {}}
    s.state.set_room((16, 1410))
    s.comeback.tick()                                  # (seen in the party: was_member)
    return s, sent, logs


feed = lambda s, *ls: [s._line([(l, Style())]) for l in ls]

# --- 1: dropped right after a portal: noted as dropped, fetched when back in
s, sent, logs = make()
s._recent_sent = [(time.time() - 2, "go hole")]   # (everyone came through 'go hole' 2 s ago)
feed(s, "Buddy is no longer following you.", "Buddy just disconnected!!!")
check(f"dropped just after the portal: noted as dropped ({s.comeback.missing})",
      (s.comeback.missing.get("Buddy") or {}).get("why") == "dropped")
sent.clear()
feed(s, "Buddy just entered the Realm.")
check(f"back in: asked where he is ({sent})", any(x.startswith("/Buddy @where") for x in sent))

# (a member who left the portal behind with nothing after it: still nothing — the portal wait gets them through)
s, sent, logs = make()
s._recent_sent = [(time.time() - 2, "go hole")]
feed(s, "Buddy is no longer following you.")
check(f"just the portal's 'no longer following': not missing ({s.comeback.missing})", "Buddy" not in s.comeback.missing)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
