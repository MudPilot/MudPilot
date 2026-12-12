"""Qzyphus 12-12: "didn't pick up party members quest flag correctly for entry to small pyramid". The leader asked
Grimor '@flags 134' (DaoLordQuest 1; the entrance east needs 2+), had him '@do ask sergeant saracen' and asked again
10 s later — but the follower never re-read 'abil': the guard sergeant and his guards counted as 'monsters here', and
the last read was under 120 s old. Same answer, 1, and the trip was refused; it walked straight in on the next try.
Now a quest-style command with a party member's @flags question around it re-reads at once, NPCs standing there."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
sent = []
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: None
b.ready = lambda *a, **k: True
s._connected_at = time.time() - 3600
g.last_prompt = time.time()
g.max_hp, g.hp = 276, 276
g.view = type("V", (), {"monsters": [("guard sergeant", None), ("big stronghold guard", None)], "items": [],
                        "players": ["Qzyphus"]})()
g.party = {"Qzyphus": {}, "Grimor": {}}
now = time.time()
b._abil_read = ("done", now - 30)            # read 30 s ago (inside the 120 s @flags gap)

# just a @flags question, no quest step: the gap and the guards still hold it back (no abil spam)
b._flags_poke = now - 10
b._quest_poke = 0
check("a bare @flags inside the gap: not due", not b.flag_step_read_due(now))
sent.clear()
b._read_quest_flags()
check(f"…no 'abil' sent ({sent})", "abil" not in sent)

# the leader asked @flags, then had us 'ask sergeant saracen' 3 s ago: due, guards or not
b._flags_poke = now - 5
b._quest_poke = now - 3
check("@flags then a quest step: due", b.flag_step_read_due(now))
check("…monsters here don't block it", b._quiet_for_abil(now, npcs_ok=True) is None)
check("…but still do for an ordinary read", b._quiet_for_abil(now) == "monsters here")
sent.clear()
b._read_quest_flags()
check(f"…'abil' sent straight away ({sent})", "abil" in sent)
check("…and not due again once sent", not b.flag_step_read_due(time.time()))

# a quest step of our own with no @flags question anywhere near: the normal 10-minute gap
b._abil_read = ("done", now - 30)
b._flags_poke = now - 600
b._quest_poke = now - 3
check("a quest step with no @flags question around it: not due", not b.flag_step_read_due(now))
# the quest step only a second ago: wait for the game's answer first
b._flags_poke = now - 2
b._quest_poke = now - 1
check("a quest step 1 s ago: not yet", not b.flag_step_read_due(now))
# an old one: not due
b._quest_poke = now - 300
b._flags_poke = now - 290
check("a quest step 5 minutes ago: not due any more", not b.flag_step_read_due(now))
# still fighting / hurt rules stay
b._flags_poke = now - 5
b._quest_poke = now - 3
g.in_combat = True
check("in combat: still busy", b._quiet_for_abil(now, npcs_ok=True) == "busy")
g.in_combat = False
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
