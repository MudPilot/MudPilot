"""Dan, 2026-12-15: "if Tommy hangs low in Nanati's again I want him to relog immediately but wait, and the party leader
@bringback Tommy as soon as the room is clear, then invite him." The member with 'Go straight to waiting' skips the
1-minute looks and sits at the menu; the leader with 'auto bring-back' pages them once its room is clear."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def mk(name, uid, realm):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.username = uid
    st.logon_steps = [{"match": "Please select a realm:", "send": realm}, {"match": "Please select a character:", "send": "1"}]
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    s.logs, s.out = [], []
    s.log = lambda m, *a, **k: s.logs.append(m)
    type(s.telnet).connected = property(lambda self: True)
    s.telnet.send_line = lambda c: s.out.append(c)
    s.telnet.close = lambda: s.out.append("<closed>")
    return s

def recv(s, line):
    s._line([(line, None)])

class V:
    def __init__(self, mons):
        self.monsters = mons
        self.t = time.time()

tom = mk("Tommy", "tommy77", "2")
mis = mk("Miserable", "miserable1", "2")
tom.settings.remote_players = {"Miserable": ["hangup"]}
mis.partysync._note_me("Tommy", "lvl=30 hp=300 " + " ".join(tom.pageback.my_bits()))
tom.partysync._note_me("Miserable", "lvl=50 uid=miserable1 rk=2")

# --- receiver: straight to the menu wait, no 1-minute looks
tom.state.party = {"Miserable": {}, "Tommy": {}}
tom.settings.page_back_first = False
tom.safety._party_relog = None
tom.safety.hangup("HP 20% (below 25%)")
check("setting off: the usual 1-minute look first", tom.pageback.waiting is None and tom.safety._party_relog)
tom.pageback.waiting = None
tom.safety._party_relog = None
tom.settings.page_back_first = True
tom.safety.hangup("HP 20% (below 25%)")
check(f"setting on: waiting at the menu straight away ({tom.pageback.waiting is not None})",
      tom.pageback.waiting and tom.hold_realm and tom._want_connected and tom.safety._party_relog is None)
tom.pageback.waiting = None
tom.settings.page_back_first = True
tom.settings.remote_players = {}
tom.safety._party_relog = None
tom.safety.hangup("HP 20% (below 25%)")
check("nobody may @relog it: falls back to the usual look", tom.pageback.waiting is None and tom.safety._party_relog)
tom.settings.remote_players = {"Miserable": ["hangup"]}

# --- leader
mis._entered = True
mis.state.party = {"Miserable": {}, "Tommy": {}}
mis.settings.auto_bringback = False
recv(mis, "Tommy just disconnected!!!")
check("setting off: nothing queued", not mis.pageback._auto)
mis.settings.auto_bringback = True
recv(mis, "Stranger just disconnected!!!")
check("not a party member: ignored", not mis.pageback._auto)
recv(mis, "Tommy just disconnected!!!")
check("Tommy dropped: queued", "Tommy" in mis.pageback._auto)

pages = lambda: [c for c in mis.out if c.startswith("/p ")]
t0 = time.time()
mis.pageback._auto["Tommy"]["t"] = t0 - 30
mis.state.view = V([("goblin", None)])
mis.pageback._auto_tick(t0)
mis.pageback._auto_tick(t0 + 10)
check("monsters still in the room: no page", not pages())
mis.state.view = V([])
mis.state.in_combat = True
mis.pageback._auto_tick(t0 + 11)
mis.pageback._auto_tick(t0 + 20)
check("still in combat: no page", not pages())
mis.state.in_combat = False
mis.pageback._auto_tick(t0 + 21)
check("room just cleared: waits a few seconds", not pages())
mis.pageback._auto_tick(t0 + 26)
p = pages()
check(f"room clear 5 s: Tommy paged ({p})", len(p) == 1 and p[0].startswith("/p tommy77 @mpsync enter Tommy 2 Miserable "))
mis.pageback._auto_tick(t0 + 40)
check("not again within 45 s", len(pages()) == 1)
mis.pageback._auto_tick(t0 + 72)
check("again after 45 s (he wasn't at the menu yet)", len(pages()) == 2)

# Tommy gets the page and goes in
tom.pageback.waiting = {"t": time.time(), "until": time.time() + 600, "why": "x"}
tom._entered = False
tom.out.clear()
recv(tom, f"miserable1 is paging you from Paradigm: {pages()[-1].split(' ', 2)[2]}")
check(f"Tommy enters the realm on the page ({tom.out})", tom.out == [tom.settings.enter_realm_cmd])

recv(mis, "Tommy just entered the Realm.")
check("back in: no more pages", not mis.pageback._auto)
check("…and comeback takes over to invite him", any("Tommy" in l for l in mis.logs if "omeback" in l) or
      "Tommy" in mis.comeback.missing or mis.comeback.fetch)

# gives up after the tries
recv(mis, "Tommy just disconnected!!!")
r = mis.pageback._auto["Tommy"]
r["t"] = t0 - 30
r["n"] = mis.pageback.AUTO_TRIES
mis.pageback._clear_since = t0 - 100
mis.pageback._auto_tick(t0 + 500)
check("gives up after the last try", not mis.pageback._auto)

# no user ID shared: says so once, stops
recv(mis, "Tommy just disconnected!!!")
mis.partysync.peers["Tommy"]["me"].pop("uid", None)
mis.pageback._auto["Tommy"]["t"] = t0 - 30
mis.out.clear()
mis.pageback._auto_tick(t0 + 600)
check("no user ID: stops (logs why)", not mis.pageback._auto and any("Can't bring" in l for l in mis.logs))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
