"""soak_1206 (bug hunt 2026-12-06): a restart (the Update button, @update) while the leader is on the comeback's
Go to a member's room wrote that room into resume.json and nothing else — the loop lives in comeback.fetch['back'],
which a restart doesn't keep. Back in, the leader walked to where the member had been and stood there, loop
forgotten (soak: party Tidepool loop, Revolution's line dropped, Miserable fetching him, Update clicked — 'load_resume
-> title None, loop False', 'carry on to 13/442', then idle). Now resume.json carries on with what the fetch was for:
the loop (the regroup after the restart re-invites the member), or the Go to it interrupted."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, control
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 50
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.on_alert = lambda m: None
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


g, b, cb, w = s.state, s.bot, s.comeback, s.world
seq = [503, 496, 497, 498, 505, 506, 507, 508, 509, 510, 511, 512, 513, 443, 444, 445, 517, 518, 519, 520, 521, 522,
       523, 524, 525, 526, 527, 528, 456, 455, 454, 453, 452, 451, 450, 522, 521, 448, 447, 446, 445, 444, 443, 442,
       441, 440, 439, 438, 437, 436, 435, 434, 433, 432, 431, 430, 428, 427, 426, 425, 424, 423, 421, 420, 358, 357,
       356, 355, 354, 355, 356, 417, 418, 419, 420, 360, 361, 362, 363, 364, 365, 366, 367, 431, 503]
exits = []
for a_, c_ in zip(seq, seq[1:]):
    r = w.room((13, a_))
    exits.append(next(e for e in r.exits.values() if tuple(e.to) == (13, c_)))
mp = path_from_route(w, (13, 503), exits, name="Tidepool test loop")
mp.resolve_note = ""
mp.filename = os.path.join(tempfile.gettempdir(), "TFTPTEST.mp")      # a saved loop (resume.json names its file)
b.goto_bg = lambda room, done=None, then=None, **k: b.goto(room, then=then) if then is not None else b.goto(room)
d = tempfile.mkdtemp()
box = control.ControlBox(s, folder=d)


def at(room):
    g.candidates = [(13, room)]
    g.pending.clear()


def resume():
    box.write_resume()
    with open(os.path.join(d, "resume.json"), encoding="utf-8") as f:
        return json.load(f)


g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
b.x._own_party = True

# 1. on the loop, Revolution's line drops; the leader is on the comeback's Go to his room when the Update restart comes
at(445)
b.start_path(mp, loop=True, checked=True)
b.idx = 40
cb._ask_where("Revolution")
cb.answer("Revolution", "{Rugged Shoreline - map 13 room 442; exits: east, north, northeast, south}")
check(f"the comeback's Go to Revolution is walking ({b.path and b.path.title})",
      b.walking and b.path is not None and b.path.title.startswith("Go to "))
r = resume()
check(f"resume.json carries on with the loop ({r.get('path_file')}, walking {r.get('walking')}, loop {r.get('loop')})",
      r.get("path_file") == "TFTPTEST.mp" and r.get("walking") and r.get("loop"))
check(f"...not a Go to Revolution's old room ({r.get('goto')})", not r.get("goto"))
cb.fetch = None
b.stop("test")

# 2. a Go to somewhere (then the loop) interrupted by a fetch: carry on to that Go to, then the loop
at(503)
b.goto((13, 420), then=mp)
check(f"a Go to 13/420 then the loop ({b.path and b.path.title}, after {b.after_goto and b.after_goto.title})",
      b.walking and b.after_goto is mp)
cb._ask_where("Revolution")
cb.answer("Revolution", "{Rugged Shoreline - map 13 room 512; exits: north, south}")
r = resume()
check(f"fetching mid Go to: resume goes on to 13/420 then the loop ({r.get('goto')}, {r.get('path_file')})",
      r.get("goto") == [13, 420] and r.get("path_file") == "TFTPTEST.mp")
cb.fetch = None
b.stop("test")

# 3. a plain Go to (no fetch) is unchanged
at(503)
b.goto((13, 420), then=mp)
r = resume()
check(f"a plain Go to: as before ({r.get('goto')}, {r.get('path_file')})",
      r.get("goto") == [13, 420] and r.get("path_file") == "TFTPTEST.mp")
b.stop("test")

# 4. walking the loop itself: unchanged
at(503)
b.start_path(mp, loop=True, checked=True)
r = resume()
check(f"walking the loop: as before ({r.get('path_file')}, {r.get('loop')}, goto {r.get('goto')})",
      r.get("path_file") == "TFTPTEST.mp" and r.get("loop") and not r.get("goto"))

# 5. Revolution's line drops; he's back in our own room and joins at once while we rest (the comeback's 'invite'
#    phase): the walk isn't held for him any more (soak 12-06: held 4+ min, resting at full HP, him in the party)
b.stop("test")
at(433)
b.start_path(mp, loop=True, checked=True)
cb.fetch = None
cb.missing["Revolution"] = {"t": time.time() - 20, "why": "dropped"}
cb.fetch = {"name": "Revolution", "phase": "invited", "room": (13, 433), "back": (mp, True), "t": time.time() - 5,
            "t0": time.time() - 20}
g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
g.resting = True
cb.tick()
check(f"back in the party while we rest: the fetch is over ({cb.fetch and cb.fetch.get('phase')})", cb.fetch is None)
check(f"...nothing holds the walk for him ({cb.holding()})", cb.holding() is None)
g.resting = False

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
