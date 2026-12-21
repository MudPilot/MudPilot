"""Live 2026-12-20 16:33 (0.8.300, stock board): a locked door only the followers could bash. The leader asked them
('@do bash south') and tried 'open south' every 3 s while they worked. Their failed tries ("You see Bob attempt to
bash the door to the south.") were read as the door opening, so the leader walked into it ("The door is closed!"),
and when a follower really bashed it open ("You see Ann bash the door to the south.") nothing changed any more. Every
'open south' after that got "The door was already open." — not understood (only "is already open" was) — so the
leader sent 'open south' every 3 s and re-asked everyone to bash every 20 s for 45 s, door open, until Dan walked."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import Step
from mudpilot.doorhelp import DONE_RE

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 40
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.state.inv_at = float("inf")
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.on_no_route = lambda m: None
w, b, g = s.world, s.bot, s.state
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def path(title, steps):
    return type("P", (), {"steps": steps, "title": title, "is_loop": False, "filename": "", "needed_item": "",
                          "resolved": True})()


g.level, g.max_hp, g.hp, g.max_hp_read = 40, 700, 700, True
g.party = {"Tester": {}, "Grimor": {}}
s.comeback.leading = lambda: True
b.x.leading = lambda: True
door = (2, 176)                                      # S: '[or 81 picklocks]' — the follower can, the leader can't
ex = w.room(door).exits["S"]
g.candidates = [door]; g.picklocks, g.strength = 0, 40
g.carrying, g.keys = "vortex staff (Weapon Hand)", ""; g.inv_seq += 1
s.partysync.command("Grimor", "me lvl=40 str=40 pick=120 hp=300 cls=Thief")
s.partysync.members = lambda: ["Tester", "Grimor"]
s.partysync.peers["Grimor"]["t"] = time.time()
g.view = RoomView(w.room(door).name, {"N", "S"}, [], [], ["Grimor"], time.time(), closed={"S"})
b._fetch_door_key = lambda room, d, ex_: False
b.route_around = lambda here_, d, why: False
b.walking, b.path, b.idx = True, path("Go to 2/2519", [Step("S", 0, "S", [], door, ex.to)]), 0
b._lock_tries, b._lock_room, b._unlocked, b._help_door = {}, door, None, None
b._cool.clear()


def tick(n=1):
    for _ in range(n):
        b._door_wait_until = 0
        g.pending.clear()
        b._step_sent_at = 0
        if b._locked_dir is None and b._help_door is not None:
            b._locked_dir = "S"
        b.walk([], True)


tick(4)
check(f"(setup) the follower is asked and the leader tries 'open south' ({sent})",
      any(c.startswith("/Grimor @do") for c in sent) and "open south" in sent)
# a failed try of theirs is not the door opening
b.note_line("You see Grimor attempt to bash the door to the south.")
sent.clear(); tick(3)
check(f"'attempt to bash' (it held): no walking into the shut door ({sent})", "s" not in sent and "S" not in sent)

# the door's open, and 'open south' says so the stock board's way
if b._help_door:
    b._help_door["next"] = 0
sent.clear(); tick()
check(f"(setup) still trying 'open south' ({sent})", "open south" in sent)
b.note_line("The door was already open.")
sent.clear(); tick(2)
check(f"'The door was already open.' → walks through ({sent})", "s" in sent or "S" in sent)
check("…and stops asking/opening", "open south" not in sent and not any("@do" in c for c in sent))

# the same when a helper's real bash shows up after a failed one (same room view)
b.walking, b.idx, b._help_door, b._locked_dir, b._opened = True, 0, None, None, None
b._bash_help = None
g.view = RoomView(w.room(door).name, {"N", "S"}, [], [], ["Grimor"], time.time(), closed={"S"}); g.view_seq += 1
sent.clear(); tick(4)
b.note_line("You see Grimor attempt to bash the door to the south.")
tick()
b.note_line("You see Grimor bash the door to the south.")
sent.clear(); tick(2)
check(f"the helper's real bash after a failed one → walks through ({sent})", "s" in sent or "S" in sent)

# only "The door was already open." (no bash lines seen at all — the stock board's answer to 'open')
b.walking, b.idx, b._help_door, b._locked_dir, b._opened = True, 0, None, None, None
b._bash_help = None
g.view = RoomView(w.room(door).name, {"N", "S"}, [], [], ["Grimor"], time.time(), closed={"S"}); g.view_seq += 1
sent.clear(); tick(4)
check(f"(setup) asked and trying 'open south' again ({sent})", "open south" in sent and "s" not in sent)
b.note_line("The door was already open.")
sent.clear(); tick(2)
check(f"'The door was already open.' alone → walks through ({sent})", "s" in sent)

check("a follower helping stops on 'The door was already open.' too", DONE_RE.match("The door was already open."))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
