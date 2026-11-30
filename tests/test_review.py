"""Code review 2026-11-29 (0.8.227.9 → 0.8.227.18), four fixes:
1. passing a boss's room: the first walk-in is timed too (walk() built its run-through set before _boss_ahead added
   the boss room, so a Go to — which passes each boss once — was never timed);
2. the Wooden Hut's friendly Enigma Lord turned hostile (alone in the room, kicking us) is fought back;
3. another leader's disband doesn't hold back an ordinary invite from someone else (only @join was let through);
4. '@reloop' on a follower: its leader's MudPilot is told first, so it doesn't go and fetch it back."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_review"))
from types import SimpleNamespace
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")


class Tel:
    connected = True
    def __init__(self, wire): self.wire = wire
    def send_line(self, x): self.wire.append(x)
    def __getattr__(self, k): return lambda *a, **kw: None


def session(name, world=None):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.party_sync = True
    s = Session(st, world_path=world) if world else Session(st)
    s._no_log_file = True
    wire, logs = [], []
    s.telnet = Tel(wire); s._entered = True
    s.log = lambda m, *a, **k: logs.append(m)
    return s, st, wire, logs


# ---- 1. boss pass-through: the first walk-in is timed
s, st, wire, logs = session("Miserable", DB)
st.boss_no_stop = []; st.boss_stop_pct = 0; st.auto_sneak = False
s.bosses.save = lambda: None; s.bosses.data = {}
b = s.bot
b.hostile = lambda rec: True
b.st.max_hp = b.st.hp = 500
HARB, A, C = (16, 10249), (16, 10248), (16, 10250)
steps = [Step("0", 0, "N", room=A, dest=HARB), Step("0", 0, "N", room=HARB, dest=C),
         Step("0", 0, "N", room=C, dest=(16, 10251))]
mp = SimpleNamespace(title="Go to 16/10251", filename=None, steps=steps, resolved=True)
b.path, b.walking, b.idx, b.loop = mp, True, 0, False


class Clock:
    period = 5.0; rem = 1.0; learned = True; last_round = 0
    def left(self, now=None): return (self.rem, self.rem / self.period)


s.clock = Clock()
b.st.candidates = [A]
b.st.view = RoomView(name=s.world.room(A).name, exits=set(), monsters=[], t=time.time())
calls = []
real = b._round_wait
b._round_wait = lambda step, rt: (calls.append(step.dest in rt), real(step, rt))[1]
wire.clear()
try:
    b.walk([], [])
except Exception as e:
    print("walk raised", repr(e))
check(f"a Go to past Harbinger, late in the round: the first walk-in is timed ({calls})", calls[:1] == [True])
check(f"…held at the door ({b.status!r}, sent {wire})", b.status.startswith("Timing the round")
      and not any(x.lower() in ("n", "north") for x in wire))

# ---- 2. the Enigma Lord turned hostile, alone in the room
s, st, wire, logs = session("Miserable", DB)
st.auto_combat = st.auto_nuke = True; st.aoe_safety = False
b, g, w = s.bot, s.state, s.world
ROOM = (17, 2586)
g.candidates = [ROOM]


def lone():
    v = RoomView("Wooden Hut", set()); v.monsters = [("Enigma Lord", w.identify_monster("Enigma Lord"))]
    g._resolve_monsters(v); g.view = v
    return v


v = lone()
check(f"one Enigma Lord here reads as the NPC ({v.monsters[0][1]['num']})", v.monsters[0][1]["num"] == 755)
check("…and isn't attacked while he's quiet", not b.attackable())
b._note_aggro("The Enigma Lord kicks you in the stomach for 60 damage!")
att = [r["num"] for _sh, r in b.attackable()]
check(f"he kicks us: he's the hostile twin now, fought back ({att})", att == [921])
check(f"…not held as a friendly for area spells ({b._aoe_friendly()})", not b._aoe_friendly())
lone()      # a look between swings
att = [r["num"] for _s, r in b.attackable()]
check(f"…still fought after a fresh look ({att})", att == [921])
b._npc_turned = (ROOM, time.time() - 31) + b._npc_turned[2:]
check("…30 s since the last swing: the NPC again", not b.attackable())
# the existing case: two here, the twin hit us and died — the friendly one left is still left alone
b._npc_turned = None; b._aggro = {}
v2 = RoomView("Wooden Hut", set())
v2.monsters = [("Enigma Lord", w.identify_monster("Enigma Lord")), ("Enigma Lord", w.identify_monster("Enigma Lord"))]
g._resolve_monsters(v2); g.view = v2
b._note_aggro("The Enigma Lord kicks you in the stomach for 40 damage!")
att = [r["num"] for _s, r in b.attackable()]
check(f"two here, one kicks: only the twin is fought ({att})", att == [921])
lone()
check("…it dies: the NPC left alone isn't attacked", not b.attackable())
b.st.party = {"Revolution": {}, "Miserable": {}}
b._note_aggro("The Enigma Lord kicks Revolution for 50 damage!")
att = [r["num"] for _s, r in b.attackable()]
check(f"the lone one kicking a party member is fought too ({att})", att == [921])

# ---- 3. another leader's disband doesn't hold back an ordinary invite
s, st, wire, logs = session("Revolution")
s.players.get("Miserable")["join_if_invited"] = True
s.players.get("Evolution")["join_if_invited"] = True
s.state.party = {"Evolution": {}, "Revolution": {}}
s.partysync.command("Evolution", "disband")
check("Evolution's disband: the pause is on", s._party_hold_until > time.time() and s._party_hold_who == "Evolution")
wire.clear(); logs.clear()
s.players.feed_line("Miserable has invited you to join his party.")
check(f"Miserable's plain invite (join if invited): joined ({wire})", "join Miserable" in wire)
check("…no 'Not joining' refusal", not any("Not joining" in m for m in logs))
check("…logged as joining", any("Joining Miserable" in m for m in logs))
wire.clear(); logs.clear()
s.players.feed_line("Evolution has invited you to join his party.")
check(f"the disbanding leader's own invite is still held ({wire})", "join Evolution" not in wire)
check("…and not logged as joining", not any("Joining Evolution" in m for m in logs))
check("…the invite flag is put back", not s.remote.__dict__.get("_asked_invite"))

# ---- 4. @reloop on a follower: the leader isn't sent chasing it
fs, fst, fwire, flogs = session("Phrixas")
loop = SimpleNamespace(title="Dark Wyrms2", filename=r"C:\x\paths\DRKWYRM2.mp", steps=[], resolved=False)
fs.paths = [loop]; fs.bot.start_path = lambda mp, loop=False, **k: None
fs.bot.note_loop(loop)
fs.bot.x._following = "Miserable"
fs.partysync.peers["Miserable"] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time()}
fs.remote.c_reloop("Miserable", "")
check(f"the follower tells its leader's MudPilot before leaving ({fwire})",
      "/Miserable @mpsync leaving" in fwire and "leave" in fwire
      and fwire.index("/Miserable @mpsync leaving") < fwire.index("leave"))
ls, lst, lwire, llogs = session("Miserable")
ls.state.party = {"Miserable": {}, "Phrixas": {}}
lb = ls.bot
lb.walking, lb.loop = True, True
lb.path = SimpleNamespace(title="Loop", filename=None, steps=[], resolved=True)
ls.comeback.leading = lambda: True
ls.partysync.command("Phrixas", "leaving")
lwire.clear()
ls.comeback.feed_line("Phrixas is no longer following you.")
check(f"the leader doesn't go after it ({ls.comeback.missing}, sent {lwire})",
      not ls.comeback.missing and not any("@where" in x for x in lwire))
# without the notice (the old way) it would have: the check above isn't passing by accident
ls2, _s2, lwire2, _l2 = session("Miserable")
ls2.state.party = {"Miserable": {}, "Phrixas": {}}
ls2.bot.walking, ls2.bot.loop = True, True
ls2.bot.path = SimpleNamespace(title="Loop", filename=None, steps=[], resolved=True)
ls2.comeback.leading = lambda: True
ls2.comeback.feed_line("Phrixas is no longer following you.")
check(f"…(without the notice it goes after them: {ls2.comeback.missing})", "Phrixas" in ls2.comeback.missing)
# a MegaMUD leader (no party sync from it) is sent nothing
fs2, _st2, fwire2, _l3 = session("Phrixas")
fs2.paths = [loop]; fs2.bot.start_path = lambda mp, loop=False, **k: None
fs2.bot.note_loop(loop); fs2.bot.x._following = "Megaman"
fs2.remote.c_reloop("Megaman", "")
check(f"a leader without MudPilot isn't sent @mpsync ({fwire2})",
      not any("@mpsync" in x for x in fwire2) and "leave" in fwire2)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
