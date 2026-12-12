"""Dan, 2026-12-08: on a stock board MudPilot sent 'abil' ~3 times in 90 s. A stock board's 'abil' is race abilities and
Coin Handling — no quest flags — so off Paradigm: read once a session, never again after say/ask/drop/read, no
half-hourly re-read. Anywhere: MudPilot's own drops (junk) / puts (stash) aren't quest steps."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
s = Session(st); s._no_log_file = True
b, w = s.bot, s.world

# stock board
w.paradigm = False
b._quest_poke = 0
for cmd in ("say hello", "ask sphinx stars", "read sign", "drop rusty dagger"):
    b.note_quest_cmd(cmd)
check("stock: say/ask/read/drop don't queue an abil re-read", not b._quest_poke)
b._abil_read = ("done", time.time() - 4000)       # read once, over an hour ago
s.state.abil_seen_at = time.time() - 4000          # …and the board answered it
check("stock: no half-hourly re-read", b._read_quest_flags() is False and b._abil_read[0] == "done")

# Paradigm
w.paradigm = True
b.note_quest_cmd("drop rusty dagger", True)
b.note_quest_cmd("put sword in chest", True)
check("Paradigm: MudPilot's own drop / put isn't a quest step", not b._quest_poke)
b.note_quest_cmd("drop rusty dagger", False)
check("Paradigm: a drop you typed still is", b._quest_poke)
b._quest_poke = 0
b.note_quest_cmd("ask sphinx stars", True)
check("Paradigm: a path's 'ask' still is", b._quest_poke)

# 'pro' on a stock board: it's your profile settings, no 'Location:' (Dan 12-08: sent mid-fight). Never sent off Paradigm
w.paradigm = False
s.state.locate_ok = 0
b._locate_at = 0
check("stock: never asks pro, not even once", b.locate_off() and not b.locate_now("test"))
b.resume = None
b.rego()
check("…Rego doesn't switch it back on", b.locate_off())
s.state.locate_ok = 1                             # you typed it and it gave a room number: this board has one
check("…a real answer does", not b.locate_off())
w.paradigm = True
b._no_locate, b._locate_failed = False, 0
s.state.locate_ok = 0; b._locate_ok_mark = 0
check("Paradigm: pro still asked", not b.locate_off())

# back in the realm (training form, editor): stock = no second read this login; Paradigm = read again (Dan, 12-09)
import types
from mudpilot.gamestate import RoomView


def back_in(paradigm):
    w.paradigm = paradigm
    s.telnet.connected = True
    s._connected_at = time.time() - 600
    s.state.abil_seen_at = time.time() - 300       # answered once this login
    b._abil_read = ("done", time.time() - 300)
    s._entered, s._left_at = False, time.time() - 5
    s.state.view = RoomView("Adventurer's Guild", set(), [], [], [], time.time())
    s.poll()
    return b._abil_read


s.telnet = types.SimpleNamespace(connected=True, send_line=lambda *a: None, close=lambda: None)
r = back_in(False)
check(f"stock: back from training, no abil again ({r})", r and r[0] == "done")
r = back_in(True)
check(f"Paradigm: back in the realm, flags read again ({r})", r is None or r[0] == "sent")

# 12-12, Omni: a stock board that DOES have quest flags (PhoenixQuest 133) — a member asked @flags re-reads them, and a
# quest-style command counts (the members answered PhoenixQuest 1 / 2 from hours before; everyone was on 4)
w.paradigm = False
st.known_abils = {"133": 1}
w.abil_names = {**(getattr(w, "abil_names", {}) or {}), 133: "PhoenixQuest"}
s.state.abil_names[133] = "PhoenixQuest"
check("Omni: PhoenixQuest counts as a quest flag", b._has_quest_flags())
b._quest_poke = 0
b.note_quest_cmd("ask talespinner morukai")
check("Omni: a quest-style command queues a re-read", b._quest_poke)
b._quest_poke = 0
b._abil_read = ("done", time.time() - 4000)
s.state.abil_seen_at = time.time() - 4000
b._flags_poke = time.time() - 6                    # a party member's @flags, 6 s ago
b._take_abil_answer = lambda now: False
b._quiet_for_abil = lambda now, npcs_ok=False: None
b.ready = lambda *a, **k: True
sent = []
b.send = lambda c, *a, **k: sent.append(c)
check(f"Omni: a member's @flags re-reads abil ({sent})", b._read_quest_flags() is True and sent == ["abil"])
st.known_abils = {}
b._abil_read = ("done", time.time() - 4000)
sent.clear()
check("stock board with no quest flags: still once a session", b._read_quest_flags() is False and not sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
