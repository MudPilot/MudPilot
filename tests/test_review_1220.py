"""Review 2026-12-20 of the 12-20 hunt patches as they sit together:
1. cohesion_gates: a follower's '@mpsync gate' fired on chat — "Bob gossips: you may not go through this exit" made
   the leader wall its exit for an hour and stop its loop there. Only the game's own line counts.
2. errands_v2 + pathing_sim (worn key): what the worn key replaced only went back on after "You successfully unlocked
   the door." When the worn key was a dud there ('Your command had no effect.') or the door never unlocked in the
   minute, the replaced item stayed in the pack for good.
3. live_pve_v2 (escape @comeback): '_followed' is whoever we last followed, kept for hours — a solo character's
   sys goto escape sent '@comeback' to an old leader, whose MudPilot would leave its loop to come for us."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_review_1220"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.megamud_files import Step
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


# --- 1. chat isn't a gate that turned us back
st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
f = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); f._no_log_file = True
f.telnet.sock = object(); f._entered = True
fsent = []; f.telnet.send_line = lambda c: fsent.append(c)
f.log = lambda m, *a, **k: None
f.state.candidates = [(3, 814)]
f.bot.x._following = "Miserable"
f.partysync.peers = {"Miserable": {"t": time.time()}}
for line in ("Bob gossips: you may not go through this exit lol", "Zed telepaths: You do not have the appropriate item",
             'Bob says "you have not progressed far enough"'):
    f._line([(line, Style())])
check(f"chat with a gate's words: no '@mpsync gate' ({fsent})", not any("@mpsync gate" in c for c in fsent))
f._line([("You may not go through this exit.", Style())])
check(f"…the game's own line still tells the leader ({fsent})", any(c.startswith("/Miserable @mpsync gate 3/814") for c in fsent))

# --- 2. the worn key's put-back when the door doesn't unlock
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 50; st.board = "Stock"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
sent = []
s.log = lambda m, *a, **k: None
s.send = lambda c, from_bot=False: sent.append(c)
b, g = s.bot, s.state
try:
    os.remove(b._key_dud_file())
except OSError:
    pass
ROOM = (7, 1257)


def setup():
    try:
        os.remove(b._key_dud_file())
    except OSError:
        pass
    b._key_dud_set = None
    b.__dict__.pop("_lock_keys", None)
    b._key_worn, b._key_wear_back = {}, None
    g.carrying = "phoenix feather (Neck), glowing red amulet, longsword (Weapon Hand)"
    g.keys = ""
    g.inv_seq += 1
    g.strength, g.picklocks = 60, 0
    s.route_char()
    g.candidates = [ROOM]
    b._lock_room, b._lock_tries, b._unlocked = ROOM, {}, None
    b._locked_dir, b._door_wait_until, b._timed_dir = "E", 0, None
    b.walking, b.path = True, type("P", (), {"steps": [Step("E", 0, "E", [], ROOM, (7, 1282))], "title": "Go to 7/1282",
                                             "is_loop": False, "filename": "", "needed_item": "", "resolved": True})()
    b.idx = 0


def tick():
    sent.clear()
    b._door_wait_until = 0
    try:
        b.walk([], True)
    except Exception as e:
        print("walk:", e)


setup()
tick()
b.note_line("You must be wearing that item to use it!")
check(f"key put on ({sent})", "eq glowing red amulet" in sent)
g.carrying = "phoenix feather, glowing red amulet (Neck), longsword (Weapon Hand)"
tick()
check(f"…tried again ({sent})", any(c.startswith("use glowing red amulet") for c in sent))
sent.clear()
b.note_line("Your command had no effect.")
check(f"the worn key did nothing here: the feather goes back on ({sent})", "eq phoenix feather" in sent)

setup()
tick()
b.note_line("You must be wearing that item to use it!")
kb = b._key_wear_back
check("key put on, put-back remembered", bool(kb))
if kb:
    b._key_wear_back = (kb[0], kb[1], kb[2], time.time() - 61)
sent.clear()
b.note_line("You hear a noise to the north.")
check(f"door never unlocked in the minute: the feather still goes back on ({sent})", "eq phoenix feather" in sent)
b.walking, b.path = False, None

# --- 3. a solo escape doesn't call an old leader back
st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"
st.hangup_low_hp, st.hangup_hp_pct = True, 25
st.sys_gotos, st.sys_goto_cmds, st.sys_goto_escape = True, "sil", True


def make():
    s = Session(st)
    sent = []

    class T:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): self.connected = False
    s.telnet = T()
    s.send = lambda c, from_bot=False: sent.append(c)
    g = s.state
    g.max_hp, g.hp = 248, 248; g.max_hp_read = True
    g.candidates = [(7, 1342)]
    g.party = {}
    s._entered = True; s._connected_at = time.time() - 100; s._entered_at = time.time() - 100
    s.safety._was_in = True; s.safety._hp_armed = True
    s._line([("[HP=248/KAI=20]:", Style())]); s.safety.tick()
    return s, sent


for label, ago, want in (("solo, followed Miserable 2 h ago", 7200, False),
                         ("party just dropped by the goto (followed a moment ago)", 3, True)):
    s, sent = make()
    s.bot.x._following = None
    s.bot.x._followed, s.bot.x._followed_t = "Miserable", time.time() - ago
    s.safety._hp_drop_at = time.time()
    s._line([("[HP=60/KAI=5]:", Style())]); s.safety.tick()
    s.state.candidates = [(1, 2189)]
    s._line([("[HP=60/KAI=5]:", Style())]); s.safety.tick()
    got = any("@comeback" in c for c in sent)
    check(f"{label}: escaped ({'sys goto sil' in sent}), @comeback sent = {got}", "sys goto sil" in sent and got == want)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
