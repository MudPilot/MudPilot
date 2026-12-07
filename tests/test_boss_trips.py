"""2026-12-06 bug hunt (boss trips).
1. Miserable PVE 12-05 22:44 killed the Bloody Executioner by hand: a cast between rounds printed *Combat Off* (which
   empties the room list) and no look came before "With an awful cackle the madman sheds his clothes and vanishes!" +
   2,000,000 exp. No kill was recorded, so 3 min later a Go to Lud's Smithy stopped before his (dead) room.
2. Evolution 12-04 19:00:18, 1 s after entering the realm in a look-alike room (not located yet): the boss hunt ranked
   from nowhere — "guardian golem is due, but there's no route to 1/1797 from here" — and booked its next look 30 h off.
"""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, from_bot=False: None
s.bosses.save = lambda: None
s.bosses.data = {}
logs = []
s.log = lambda m, *a, **k: logs.append(m)
def feed(*lines):
    for ln in lines:
        for segs in s.ansi.feed(ln + "\r\n"):
            s._line(segs)
        s.state.feed_partial(s.ansi.partial_text())

# ---- 1. the Executioner dies with the room list emptied by *Combat Off*
P = "[HP=604/MA=255]:"
s.state.candidates = [(17, 161)]
feed(P, "Northern Road", "Also here: Bloody Executioner.", "Obvious exits: west, northwest, southeast", P)
check("he's in the room", [b["name"] for b in s.bosses.bosses_in_view()] == ["Bloody Executioner"])
feed(P + "sfog", P + "*Combat Off*", P + "You raise your hands in the air!", P + "A dense grey cloud billows through the room!",
     P + "c", P + "*Combat Engaged*")
check("*Combat Off* emptied the room list (no look since)", not s.bosses.bosses_in_view())
feed(P + "The Bloody Executioner cleaves you for 85 damage!", P + "Bloody Executioner is shocked for 5 damage!",
     P + "The Bloody Executioner swipes at you with their mithril executioner's axe, but you dodge!",
     P + "Bloody Executioner retches uncontrollably!", P + "Bloody Executioner fumbles about dazedly!",
     P + "You move your hands about in an intricate pattern!", P + "A blazing comet strikes Bloody Executioner for 141 damage!",
     P + "38 gold drop to the ground.", "93 silver drop to the ground.", "197 copper drop to the ground.",
     P + "With an awful cackle the madman sheds his clothes and vanishes!", P + "You gain 2000000 experience.",
     P + "*Combat Off*", P)
feed("", "Northern Road", "You notice 38 gold crowns, 93 silver nobles, 197 copper farthings,",
     "executioner's hood, black mithril bracers here.", "Obvious exits: west, northwest, southeast", P)
r = s.bosses.data.get("811") or {}
check(f"his kill is recorded ({[l for l in logs if 'Boss' in l]})", r.get("dead_since") and len(r.get("kills") or []) == 1)
check("…so stop-before-boss sees him dead (no stop at 17/594)",
      s.bot._boss_dead({"num": 811, "name": "Bloody Executioner"}))

# not for a plain kill when the boss isn't named in the lines before it (he walked off; a zombie died)
logs.clear()
s.bosses.data = {}
feed(P, "Northern Road", "Also here: Bloody Executioner, stitched zombie.", "Obvious exits: west, northwest, southeast", P)
feed(P + "*Combat Off*", P + "You move your hands about in an intricate pattern!",
     P + "A blazing comet strikes stitched zombie for 300 damage!", P + "The stitched zombie falls apart!",
     P + "You gain 3000 experience.", P + "*Combat Off*", P)
feed("", "Northern Road", "Obvious exits: west, northwest, southeast", P)
check(f"a zombie's exp isn't his kill ({logs})", not [l for l in logs if "Boss killed" in l])
feed(P, "Northern Road", "Also here: Bloody Executioner, stitched zombie.", "Obvious exits: west, northwest, southeast", P)
feed(P + "*Combat Off*", P + "The Bloody Executioner cleaves you for 85 damage!",
     P + "A blazing comet strikes stitched zombie for 300 damage!", P + "The stitched zombie falls apart!",
     P + "You gain 3000 experience.", P + "*Combat Off*", P)
check("…nor when he hit us as the zombie died (3,000 exp isn't a 2,000,000 boss)", "811" not in s.bosses._pending
      and 811 not in s.bosses._pending)
# nor when he was seen in another room
s.bosses.data = {"811": {"name": "Bloody Executioner", "kills": [], "seen": time.time(), "seen_room": [17, 594]}}
feed(P + "*Combat Off*", P + "A blazing comet strikes Bloody Executioner for 300 damage!",
     P + "With an awful cackle the madman sheds his clothes and vanishes!", P + "You gain 2000000 experience.", P)
check("seen in another room: not credited here", not s.bosses._pending)

# ---- 2. boss hunt waits until we know where we are
s2 = Session(config.Settings(), world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s2._no_log_file = True
s2.settings.save = lambda: None
s2.bosses.save = lambda: None
s2.bosses.data = {}
logs2 = []
s2.log = lambda m, *a, **k: logs2.append(m)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s2.telnet = Tel(); s2._entered = True
b, w = s2.bot, s2.world
golem = next(m for m in w.monsters.values() if m["name"] == "guardian golem" and m.get("regen_h"))
class Loop:
    title = "Hidden Copse"; steps = []; is_loop = True; resolved = True
b.walking, b.loop, b.path = True, True, Loop()
s2.settings.boss_hunt_on = True
s2.state.max_hp = s2.state.hp = 800
calls = []
b.plan_route = lambda a, c, ask=None: [1] * 40 if a else None
b.keyed_route = lambda a, c, **k: None
b.goto = lambda room, then=None, ask=None: calls.append(("goto", room)) or True
rec = s2.bosses.rec(golem)
rec.update(hunt=True, dead_since=time.time() - golem["regen_h"] * 3600 - 60)
s2.state.candidates = [(13, 3003), (13, 2995)]                 # just in: a look-alike room, not located yet
s2.bosshunt.tick()
check(f"not located: no 'no route' and nothing booked ({logs2})",
      not any("no route" in l for l in logs2) and not rec.get("check_at") and rec.get("hunt_tried") is None and not calls)
s2.state.candidates = [(13, 3003)]                             # 'pro' answered
s2.bosshunt.tick()
check(f"located: off to the golem ({calls})", calls and calls[0][0] == "goto" and s2.bosshunt.active)


# ---- 3. a hunt goes where the boss comes back, not where a wanderer died
ex = w.monsters[811]
r3 = {"kills": [{"t": 1, "by": "you", "room": [17, 161]}], "seen_room": [17, 161]}
check(f"Executioner killed on the Northern Road: hunt goes to his rooms ({s2.bosshunt._room_for(ex, r3)})",
      s2.bosshunt._room_for(ex, r3) in {tuple(x) for x in ex["spawn_rooms"]})
r3["kills"].append({"t": 2, "by": "you", "room": [17, 593]})
check("…killed in one of his rooms: that one", s2.bosshunt._room_for(ex, r3) == (17, 593))
check("the golem: its own room as ever", s2.bosshunt._room_for(golem, {"kills": [{"room": [1, 1797]}]}) == (1, 1797))

# ---- 4. your Stop ends the hunt, even when it was followed by your own Go to before the hunt looked
bh = s2.bosshunt
if not bh.active:                                               # (part 2 failed: start one by hand)
    bh._start(golem, rec, (1, 1797), [1] * 40, [], (Loop(), True), None, "should be up")
check("(a hunt is under way)", bh.active and not bh.active["arrived"])
bh.active["t"] -= 30
b._user_stop_at = time.time() - 10                              # Stop, then (resting / your own Go to) …
b.walking = True; b.status = "Walking path: Go to 15/1101"
logs2.clear(); calls.clear()
bh.tick()
check(f"Stop ended the hunt — no walk back to the loop later ({logs2})", bh.active is None
      and any("cancelled" in l for l in logs2) and not calls and b._boss_ok is None)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
