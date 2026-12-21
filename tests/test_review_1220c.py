"""Review 1220c: problems from the 0.8.301 staged patches sitting together."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp()
from mudpilot.worlddb import WorldDB
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name)


FULL = {"N": "north", "S": "south", "E": "east", "W": "west", "NE": "northeast", "NW": "northwest",
        "SE": "southeast", "SW": "southwest", "U": "up", "D": "down"}

# 1. pathing_stock FIX 1 (two raw commands before a room came back -> learn neither) blanked the command itself,
#    and a known text exit after any other raw command (a bless, 'sn') was queued as a move of '' -> the tracker
#    couldn't predict where it went (pyramid pits: it thought it stayed in 12/2069).
st = config.Settings(); st.save = lambda: None; st.board = "Stock"
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(here, "mudpilot", "bundled", "Stock.db")); s.state.world = s.world
SRC, DST = (12, 2069), (12, 2010)      # pyramid: 'jump pit'


def show(k):
    r = s.world.room(k)
    s._line([(r.name, Style())])
    s._line([("Obvious exits: " + ", ".join(FULL.get(d, d) for d in r.exits if d in FULL), Style())])


check("set-up: 12/2069 has a text exit 'jump pit' to 12/2010, and 12/2010 has look-alikes",
      any(ex.accepts("jump pit") and ex.to == DST for ex in s.world.room(SRC).exits.values())
      and len(s.world.candidates(s.world.room(DST).name, None) or s.world.by_name.get(s.world.room(DST).name.lower(), [])) > 1)
s.state.candidates = [SRC]; s.state._last_raw = None; s.state.pending.clear()
s.state.note_command("jump pit"); show(DST)
check(f"control: 'jump pit' alone -> tracked to 12/2010 ({s.state.candidates[:3]})", s.state.candidates == [DST])
s.state.candidates = [SRC]; s.state._last_raw = None; s.state.pending.clear()
s.state.note_command("mshi"); s.state.note_command("jump pit")
pend = [e for e in s.state.pending if e[0] == "move"]
check(f"a bless then 'jump pit': the queued move is 'jump pit' ({pend[-1][1] if pend else None!r})",
      pend and pend[-1][1] == "jump pit")
show(DST)
check(f"...and the tracker follows it to 12/2010 ({s.state.candidates[:3]})", s.state.candidates == [DST])

# 2. A walk-through exit ('go golden') two members didn't come through: only the first was fetched ('missing[:1]') in
#    both the new "wasn't with us" branch (party_sim_paradigm fix 1) and the learning branch — the second was never
#    noted or queued (the 30 s branch that queues them never runs: the wait is dropped at 8 s).
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import Step
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
GOLD, PORTAL = (11, 34), (11, 35)


def make_leader():
    st_ = config.Settings(); st_.save = lambda: None; st_.my_name = "Miserable"; st_.party_say_cmds = []
    s_ = Session(st_, world_path=DB); s_._no_log_file = True
    s_.on_settings_changed = lambda *a, **k: None
    sent_ = []

    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent_.append(x)
        def close(self): pass
    s_.telnet = Tel(); s_._entered = True
    s_.log = lambda m, *a, **k: None
    s_.bot.log = lambda m, *a, **k: None
    s_.bot.x._own_party = True
    s_.state.party = {"Miserable": {}, "Revolution": {}, "Buddy": {}, "Tommy": {}}
    return s_, sent_


def put(s_, room, players=()):
    g = s_.state
    g.set_room(room)
    g.view = RoomView(s_.world.room(room).name, {"e", "w"}, [], [], list(players), time.time())
    g.view_seq += 1


for label, with_us in (("weren't with us", ["Tommy"]), ("with us, didn't follow", ["Tommy", "Revolution", "Buddy"])):
    s2, sent2 = make_leader()
    put(s2, GOLD, with_us)
    s2.bot._bring_party(Step("", 0, "go golden", room=GOLD, dest=PORTAL), "go golden")
    put(s2, PORTAL, ["Tommy"])                      # Tommy followed; Revolution and Buddy didn't
    s2.bot._bring["t"] = time.time() - 9
    s2.bot._waiting_for_party_through(time.time())
    cb = s2.comeback
    fn = (cb.fetch or {}).get("name")
    check(f"{label}: Revolution fetched, Buddy queued after him (fetch {fn}, queued {getattr(cb, "queued", None)}, "
          f"missing {list(cb.missing)})", fn == "Revolution" and "Buddy" in (getattr(cb, "queued", None) or []) and "Buddy" in cb.missing)
    # a 'par' since (Buddy never left the party: still listed) — Revolution found: Buddy is next, not dropped
    s2.state.party["Buddy"] = {"t": time.time() + 1, "flags": ""}
    cb._finish()
    f2 = cb.fetch or {}
    check(f"{label}: ...after a 'par' still listing Buddy, Revolution found -> Buddy fetched next, no invite "
          f"({f2.get('name')}, no_invite {f2.get('no_invite')})", f2.get("name") == "Buddy" and f2.get("no_invite"))

# 3. party_sim_paradigm fix 4: a MudPilot member's bare @wait from another room while the comeback is already
#    fetching someone else is queued — the first 'par' (it's still in the party) dropped it from the queue.
s3, sent3 = make_leader()
s3.partysync.peers["Buddy"] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time()}
put(s3, PORTAL, ["Tommy"])
s3.bot.walking = True
s3.comeback.fetch = {"name": "Revolution", "phase": "going", "room": GOLD, "back": None, "t": time.time()}
s3.comeback.missing["Revolution"] = {"t": time.time(), "why": "left behind"}
s3.remote.c_wait("Buddy", "")
check(f"bare @wait from Buddy while fetching Revolution: queued ({getattr(s3.comeback, 'queued', None)})",
      "Buddy" in (getattr(s3.comeback, "queued", None) or []))
s3.state.party["Buddy"] = {"t": time.time() + 1, "flags": ""}
s3.comeback._finish()
check(f"...a 'par' later, Revolution found -> Buddy fetched next ({(s3.comeback.fetch or {}).get('name')})",
      (s3.comeback.fetch or {}).get("name") == "Buddy")
s3.bot.walking = False

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
