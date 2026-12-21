"""Hunt 12-20 (party_sim_paradigm, Paradigm party sim, leader + 2 MudPilot followers):
1. Revolution was held three rooms back when the leader took 'go golden' (a walk-through text exit followers follow by
   themselves). 8 s on: "Revolution didn't follow 'go golden' — fetching them; next time I'll @party it first" — the
   command went into party_say_cmds (saved), so from then on Buddy, who HAD followed, got '@party go golden' as well
   and went straight back through the portal. Someone who wasn't with us when we went says nothing about the command:
   fetch them, learn nothing (it's still learnt when a member standing with us didn't follow).
2. Walking back through 'go rift' to fetch Buddy (comeback), the leader waited 30 s on the far side for Buddy to 'come
   through' ('/Buddy @do go rift' in a room with no rift) while he stood three rooms on. The member we're on our way
   to fetch isn't brought through — nor still waited for once the comeback has gone after him.
3. 'jump plank' dropped all three in different rooms of Crystal Lake: "Revolution, Buddy didn't come through in 30 s"
   — Revolution was fetched, then "carrying on"; Buddy was only noted missing, never queued, and was left behind.
4. Buddy, held a room back, missed 'jump east'; his MudPilot said it was left behind with a bare '@wait', and the
   leader stood holding for it 45 s at the landing ("never sent @ok") while Buddy waited for the leader. A MudPilot
   member's bare @wait from another room means "come and get me"; '@wait (resting)' is still a hold."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_bring_not_with_us"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import Step

ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
GOLD, PORTAL = (11, 34), (11, 35)                    # Golden Chamber E '(Text: go golden …)' → Portal Room
RIFT, LAND = (16, 10705), (16, 10955)


def make():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
    st.party_say_cmds = []
    s = Session(st, world_path=DB); s._no_log_file = True
    s.on_settings_changed = lambda *a, **k: None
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
    return s, sent, logs


def put(s, room, players=()):
    g = s.state
    g.set_room(room)
    g.view = RoomView((s.world.room(room).name if s.world.room(room) else "Room"), {"e", "w"}, [], [],
                      list(players), time.time())
    g.view_seq += 1


def go_golden(s, with_us):
    put(s, GOLD, with_us)
    s.bot._bring_party(Step("", 0, "go golden", room=GOLD, dest=PORTAL), "go golden")
    put(s, PORTAL, ["Buddy"])                        # Buddy followed; Revolution didn't come
    s.bot._bring["t"] = time.time() - 9
    return s.bot._waiting_for_party_through(time.time())


# --- 1: Revolution wasn't with us when we went (held rooms back): no learning, fetch him
s, sent, logs = make()
go_golden(s, ["Buddy"])
check(f"'go golden' not learnt as an @party command ({s.settings.party_say_cmds})", "go golden" not in s.settings.party_say_cmds)
check(f"…Revolution is fetched (@where) ({sent})", any(x.startswith("/Revolution @where") for x in sent))
check("…and the wait is over", s.bot._bring is None)

# --- 1b: walked in after our room showed ("Revolution walks into the room…") counts as with us: learnt as before
s, sent, logs = make()
put(s, GOLD, ["Buddy"])
s.state.member_moves = {"revolution": (time.time() + 0.01, "in")}
s.bot._bring_party(Step("", 0, "go golden", room=GOLD, dest=PORTAL), "go golden")
put(s, PORTAL, ["Buddy"])
s.bot._bring["t"] = time.time() - 9
s.bot._waiting_for_party_through(time.time())
check(f"walked in behind us, then didn't follow: learnt ({s.settings.party_say_cmds})", "go golden" in s.settings.party_say_cmds)

# --- 1c: standing with us and didn't follow: learnt (unchanged)
s, sent, logs = make()
go_golden(s, ["Buddy", "Revolution"])
check(f"with us and didn't follow: learnt ({s.settings.party_say_cmds})", "go golden" in s.settings.party_say_cmds)

# --- 2: on our way to fetch Buddy through 'go rift': only Revolution is brought through
s, sent, logs = make()
s.comeback.fetch = {"name": "Buddy", "phase": "going", "room": (16, 10682), "back": None, "t": time.time()}
put(s, RIFT, ["Revolution"])
s.bot._bring_party(Step("", 0, "go rift", room=RIFT, dest=LAND), "go rift")
b = s.bot._bring or {}
check(f"fetching Buddy: the rift wait isn't for him ({b.get('names')})", "Buddy" not in (b.get("names") or []))
s, sent, logs = make()
s.state.party = {"Miserable": {}, "Buddy": {}}
s.comeback.fetch = {"name": "Buddy", "phase": "going", "room": (16, 10682), "back": None, "t": time.time()}
put(s, RIFT)
s.bot._bring_party(Step("", 0, "go rift", room=RIFT, dest=LAND), "go rift")
check(f"only Buddy in the party and we're fetching him: no wait, no '@party go rift' ({sent})",
      getattr(s.bot, "_bring", None) is None and not any("@party" in x for x in sent))
# (no fetch: Buddy is waited for as before)
s, sent, logs = make()
put(s, RIFT, ["Revolution", "Buddy"])
s.bot._bring_party(Step("", 0, "go rift", room=RIFT, dest=LAND), "go rift")
check("no fetch: both are brought through", set((s.bot._bring or {}).get("names") or []) == {"Revolution", "Buddy"})

# --- 2b: a wait set up before the comeback went for Buddy: dropped from it once the comeback has him
s, sent, logs = make()
put(s, RIFT, ["Revolution", "Buddy"])
s.bot._bring_party(Step("", 0, "go rift", room=RIFT, dest=LAND), "go rift")
put(s, LAND, ["Revolution"])
s.comeback.fetch = {"name": "Buddy", "phase": "going", "room": (16, 10682), "back": None, "t": time.time()}
sent.clear()
s.bot._waiting_for_party_through(time.time())
b = getattr(s.bot, "_bring", None)
check(f"the comeback has Buddy: the wait drops him, no '@do go rift' ({b and b.get('names')}, {sent})",
      not (b and "Buddy" in (b.get("names") or [])) and not any("@do go rift" in x for x in sent))

# --- 3: two members didn't come through: the second is queued for after the first
s, sent, logs = make()
s.bot.walking = True
s.bot._bring_to_comeback(["Revolution", "Buddy"])
cb = s.comeback
check(f"didn't come through: fetching Revolution, Buddy queued ({cb.fetch and cb.fetch['name']}, {cb.queued})",
      cb.fetch and cb.fetch["name"] == "Revolution" and "Buddy" in (cb.queued or []) and "Buddy" in cb.missing)
s.bot.walking = False

# --- 4: a MudPilot member's bare @wait from another room: go back for it, no hold
s, sent, logs = make()
s.partysync.peers["Buddy"] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time()}
put(s, LAND, ["Revolution"])
s.bot.walking = True
s.remote.c_wait("Buddy", "")
check(f"bare @wait from Buddy, not here: no hold, fetching him ({s.remote.holds}, {s.comeback.fetch})",
      "Buddy" not in s.remote.holds and s.comeback.fetch and s.comeback.fetch["name"] == "Buddy")
s.comeback.fetch = None; s.comeback.missing = {}
s.remote.c_wait("Buddy", "(resting)")
check("'@wait (resting)' is still a hold", "Buddy" in s.remote.holds and not s.comeback.fetch)
s.remote.holds.clear()
put(s, LAND, ["Revolution", "Buddy"])
s.remote.c_wait("Buddy", "")
check("bare @wait from Buddy standing with us: a hold", "Buddy" in s.remote.holds and not s.comeback.fetch)
s.remote.holds.clear()
put(s, LAND, ["Buddy"])
s.remote.c_wait("Revolution", "")
check("bare @wait from a member that isn't a MudPilot (MegaMUD): a hold, as before",
      "Revolution" in s.remote.holds and not s.comeback.fetch)
s.bot.walking = False

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
