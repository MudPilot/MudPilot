"""(Dan, 12-29) Encumbrance between 'i's: never an 'i' per coin, but work it out — 3 coins = 1 encumbrance (a report:
6,812 coins + 2,530 of gear read 4,800/4,800; 34 coins + the same gear 2,541) — plus items picked up / dropped by
their map weight. 'i' checks it once an hour in a quiet moment, and when a pickup is refused."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None; st.my_name = "Rage"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object()
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def line(t):
    g.feed_line([(t, Style())])
    b.note_line(t)


GEAR = ("chain coif (Head), greatcloak (Back), scalemail tunic (Torso), scale gauntlets (Hands), leather belt (Waist), "
        "scalemail leggings (Legs), chainmail boots (Feet), double crossbow (Weapon Hand), 10 torch, crowbar")
line("You are carrying 3 platinum pieces, 23 gold crowns, 8 copper farthings, " + GEAR)
line("You have no keys.")
line("Wealth: 32308 copper farthings")
line("Encumbrance: 2541/4800 - Medium [52%]")
check(f"read from 'i' ({g.enc})", g.enc[0] == 2541 and g.enc_read_at > 0)

# Rage's 6 hours of coins, worked out without an 'i'
sent.clear()
line("You picked up 2833 silver nobles")
line("You picked up 3971 copper farthings")
check(f"coins worked out: full ({g.enc})", g.enc[0] == 4800 and g.enc[2] == "Heavy" and g.enc[3] == 100)
check(f"no 'i' for the pickups ({sent})", "i" not in sent)
line("You dropped 300 silver nobles")
check(f"dropping coins lowers it ({g.enc})", g.enc[0] == 2530 + (34 + 6804 - 300) // 3 and g.enc[3] == 98)

# items by their map weight
w = int(s.world.gear_named("rope and grapple").get("Encum") or 0)
before = g.enc[0]
line("You dropped 1000 copper farthings")
mid = g.enc[0]
line("You picked up rope and grapple")
check(f"item picked up adds its weight ({mid} -> {g.enc[0]}, rope {w})", w > 0 and g.enc[0] == mid + w)
line("You dropped rope and grapple")
check(f"and dropping it takes it off ({g.enc[0]})", g.enc[0] == mid)
line("You dropped 2533 silver nobles")
line("You dropped 2971 copper farthings")
check(f"back down ({g.enc})", g.enc[0] == 2541 and g.enc[2] == "Medium")

# a new 'i' starts again from what the game says
line("You are carrying 8 copper farthings, " + GEAR)
line("Wealth: 8 copper farthings")
line("Encumbrance: 2600/4800 - Medium [54%]")
line("You picked up 30 copper farthings")
check(f"re-based on the new read ({g.enc})", g.enc[0] == 2600 - 2 + 12)

# once an hour, in a quiet moment
g.enc_read_at = time.time() - 30
s._connected_at = time.time() - 600
g.last_prompt = time.time()
sent.clear()
for _ in range(20):
    b.tick()
    g.pending = None
check(f"no 'i' within the hour ({sent})", "i" not in sent)
g.enc_read_at = time.time() - 3700
b._cool.pop("enc_hourly", None)
sent.clear()
for _ in range(20):                  # (other quiet-moment reads — 'par', 'st' — may go first)
    b.tick()
    if "i" in sent:
        break
    g.pending = None
check(f"'i' after an hour ({sent})", "i" in sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
