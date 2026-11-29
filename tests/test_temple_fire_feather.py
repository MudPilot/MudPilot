"""0.8.227.10 (Dan, the Temple of Fire, Massive Door: "A blast of flame jets out and burns you! is another message for a
room/fire spell that needs phoenix feather eq'd automatically and not swapped out"). Miserable PVE's Combat gear mode
swapped the phoenix feather off for the rainbow stone there. Gear modes now leave on whatever stops the room's spell;
carrying it and not wearing it in such a room puts it on (followers too); the burn line puts it straight back on."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_temple_fire"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.save_quietly = lambda *a, **k: None
st.gear_modes_on = True
st.gear_modes = {"base": {"Neck": "rainbow stone"}, "combat": {"Neck": "rainbow stone"}}
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent, logs = [], []
s.send = lambda c, from_bot=False: sent.append(c)
s.log = lambda m, *a, **k: logs.append(m)
w, b, g = s.world, s.bot, s.state
WORN = ("1 runic coin, golden headdress (Head), phoenix feather (Neck), faded shawl (Back), platinum ring (Finger), "
        "rift staff (Weapon Hand), rainbow stone, sparkling pendant")
PACK = ("1 runic coin, golden headdress (Head), rainbow stone (Neck), faded shawl (Back), platinum ring (Finger), "
        "rift staff (Weapon Hand), phoenix feather, sparkling pendant")
DOOR = (15, 1126)
check(f"the Massive Door is a Temple of Fire room ({w.rooms[DOOR].name})", "Temple of Fire" in w.rooms[DOOR].name)
g.carrying = WORN
g.candidates = [(1, 1)]
check(f"control, a safe room: Combat gear swaps the feather for the stone ({s.gearmodes.plan('combat')})",
      "wear rainbow stone" in s.gearmodes.plan("combat"))
g.candidates = [DOOR]
check(f"in the temple the feather stops the fire ({b.ward_items_here()})", "phoenix feather" in b.ward_items_here())
check(f"…Combat gear leaves it on ({s.gearmodes.plan('combat')})", not s.gearmodes.plan("combat"))
# the feather in the pack (taken off before this fix): walking in puts it on
g.carrying = PACK; b._ward_room = None; b._cool = {}
sent.clear()
b.note_line("Obvious exits: north, open door up")
check(f"walked in with it in the pack: worn ({sent})", "wear phoenix feather" in sent)
sent.clear(); b._cool = {}
b.note_line("A blast of flame jets out and burns you!")
check(f"'A blast of flame jets out and burns you!': on again at once ({sent})", "wear phoenix feather" in sent)
check("the burn line reads as the room hurting", bool(b.ROOM_BURN_RE.match("A blast of flame jets out and burns you!")))
check("a monster's attack doesn't", not b.ROOM_BURN_RE.match("The fire elemental burns you for 30 damage!"))
g.carrying = WORN; sent.clear(); b._cool = {}
b.note_line("A blast of flame jets out and burns you!")
check(f"already wearing it: nothing sent ({sent})", not sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
