"""Dan, 2026-12-27 (Tidepool): "Painful is poised to assault the room!" — on Paradigm that's a player readying a room
attack: count it as PvP. Not from the party / a friend / yourself, and not on other boards."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.hangup_on_pvp = True; st.pvp_realm = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object()
s.send = lambda c, from_bot=False: None
g = s.state
hung = []
s.safety.pvp_hangup = lambda reason, victim: hung.append(reason)
s.safety.hangup = lambda reason, manual=False: hung.append(reason)
s.safety._pvp_off_here = lambda: False
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


check("Paradigm board", s.world.paradigm)
g.view = RoomView("Rugged Shoreline, Tidepool", {"E", "W"}, [], [], ["Painful", "Manga", "Revolution"], time.time())
g.party = {"Miserable": {}, "Revolution": {}}
s.safety.feed_line("Revolution is poised to assault the room!")
check(f"party member: no hang-up ({hung})", not hung)
s.safety.feed_line("Miserable is poised to assault the room!")
check(f"yourself: no hang-up ({hung})", not hung)
st.pvp_friends = ["Manga"]
s.safety.feed_line("Manga is poised to assault the room!")
check(f"friend: no hang-up ({hung})", not hung)
s.safety.feed_line("Painful is poised to assault the room!")
check(f"stranger poised: PvP hang-up ({hung})", hung and "Painful" in hung[0] and "poised" in hung[0])
hung.clear(); s.world.paradigm = False
s.safety.feed_line("Painful is poised to assault the room!")
check(f"other boards: not PvP ({hung})", not hung)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
