"""Hunt 2026-12-20 (loops): a restart mid-loop carries on at the step it was on, not at the copy of this room nearest
step 1.

The loop_walker fix (12-06) made a comeback, Stop/Rego and a dropped line remember the loop's step, but a restart
(auto-update / control folder: several a day on the mini PC) wrote no step to resume.json — the new MudPilot took the
copy of the room nearest step 1. Tidepool (Full)-13 503 passes 13/420 at steps 64 and 75: a restart there after step
64 skipped the 10-step spur in between; at 13/445 after step 40 it walked 25 steps again from step 16."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

seq = [503, 496, 497, 498, 505, 506, 507, 508, 509, 510, 511, 512, 513, 443, 444, 445, 517, 518, 519, 520, 521, 522,
       523, 524, 525, 526, 527, 528, 456, 455, 454, 453, 452, 451, 450, 522, 521, 448, 447, 446, 445, 444, 443, 442,
       441, 440, 439, 438, 437, 436, 435, 434, 433, 432, 431, 430, 428, 427, 426, 425, 424, 423, 421, 420, 358, 357,
       356, 355, 354, 355, 356, 417, 418, 419, 420, 360, 361, 362, 363, 364, 365, 366, 367, 431, 503]

def make():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 50
    s = Session(st, world_path=DB); s._no_log_file = True
    s.send = lambda c, from_bot=False: None
    s.on_alert = lambda m: None
    w = s.world
    exits = []
    for a, c in zip(seq, seq[1:]):
        r = w.room((13, a))
        exits.append(next(e for e in r.exits.values() if tuple(e.to) == (13, c)))
    mp = path_from_route(w, (13, 503), exits, name="Tidepool test loop")
    mp.resolve_note = ""
    mp.filename = os.path.join(tempfile.gettempdir(), "TFTPTEST.mp")
    s.paths = [mp]
    return s, mp

d = tempfile.mkdtemp()
s, mp = make()
s2, mp2 = make()
check("the loop passes 13/420 at steps 64 and 75", mp.steps[63].room == (13, 420) and mp.steps[74].room == (13, 420))

def restart_at(idx, room, walking=True):
    s.bot.stop("test")
    s.state.candidates = [(13, room)]
    s.state.pending.clear()
    s.bot.start_path(mp, loop=True, checked=True)
    s.bot.idx = idx
    if not walking:
        s.bot.stop("Stopped by Revolution (@stop)")
    s.control._p = lambda name: os.path.join(d, name)
    s._want_connected = True
    s.control.write_resume()
    r = json.load(open(os.path.join(d, "resume.json"), encoding="utf-8"))
    # the new MudPilot
    s2.bot.stop("test")
    s2.bot._loop_spot = None
    s2.bot.resume = None
    s2._drop_resume = None
    s2.control._p = lambda name: os.path.join(d, name)
    s2.control.load_resume()
    s2.state.candidates = [(13, room)]
    s2.state.pending.clear()
    rr = s2._drop_resume or s2.bot.resume
    s2.bot.resume = {"path": rr["path"], "loop": rr["loop"], "after": None}
    s2.bot.rego()
    return r, s2.bot

r, b = restart_at(64, 420)
check(f"resume.json keeps the step ({r.get('step')})", r.get("step") == 64)
check(f"restart at 13/420 after step 64: on at step 64 (N round the spur), not 75 ({b.idx + 1})",
      b.walking and b.path is mp2 and b.idx == 63)
r, b = restart_at(40, 445)
check(f"restart at 13/445 after step 40: step 41, not back to 16 ({b.idx + 1})", b.walking and b.idx == 40)
r, b = restart_at(40, 445, walking=False)
check(f"stopped by a member before the restart: the step is kept too ({r.get('step')} -> {b.idx + 1})",
      r.get("step") == 40 and b.idx == 40)
# an older resume.json (no step): as before, the copy nearest step 1
json.dump({"t": time.time(), "connected": True, "walking": True, "loop": True, "title": mp.title,
           "path_file": "TFTPTEST.mp"}, open(os.path.join(d, "resume.json"), "w"))
s2.bot.stop("test"); s2.bot._loop_spot = None; s2._drop_resume = None
s2.control.load_resume()
s2.state.candidates = [(13, 445)]
s2.bot.resume = {"path": s2._drop_resume["path"], "loop": True, "after": None}
s2.bot.rego()
check(f"older resume.json: nearest step 1, as before ({s2.bot.idx + 1})", s2.bot.idx == 15)

# closed a second after a step went out, before the room came back (PVE 12-19 15:00: 'n' from 13/442 landed in 13/441,
# a look-alike; the next start trusted 13/442): no room to trust, it's found the usual way
s.bot.stop("test")
s.state.candidates = [(13, 442)]
s.state.pending.clear()
s.state.pending.append(("move", "N", [(13, 442)]))
s.control.write_resume()
r = json.load(open(os.path.join(d, "resume.json"), encoding="utf-8"))
check(f"a move in flight: no room kept ({r.get('room')})", r.get("room") is None)
s.state.pending.clear()
s.control.write_resume()
r = json.load(open(os.path.join(d, "resume.json"), encoding="utf-8"))
check(f"standing still: the room is kept ({r.get('room')})", r.get("room") == [13, 442])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
