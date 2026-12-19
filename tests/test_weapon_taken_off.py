"""12-19, Dan's omni party: Miserable went Good, and on re-entry the game took the neutral-only blades of balance off
("Your blades of balance has been removed."). MudPilot carried on with the loop bare-handed, fists can't hurt baby
red dragons, and the party went down. Now: re-read the pack, wield the best other weapon, or stop and say so."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b, g = s.bot, s.state
sent, alerts = [], []
b.send = lambda c, late_ok=False: sent.append(c)
s.on_alert = lambda m: alerts.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

w = s.world
names = {x["name"].lower(): x for x in w.gear.values()}
bob = names.get("blades of balance")
check("the map knows blades of balance (a weapon)", bob is not None)
# two other weapons in the pack, one hitting harder
pair = sorted((x for x in w.gear.values() if int(x.get("ItemType") or -1) == 1 and x["name"].lower() != "blades of balance"
               and int(x.get("Min") or 0) > 0), key=lambda x: int(x.get("Min") or 0) + int(x.get("Max") or 0))
weak, strong = pair[0]["name"], pair[-1]["name"]

g.carrying = f"blades of balance, {weak}, {strong}, platemail (Torso)"
b._inv_stale = False
b.note_line("Your blades of balance has been removed.")
check("pack re-read asked for", "i" in sent)
b._rearm_after_taken_off(time.time())
check("waits for the listing (nothing wielded yet)", not any(c.startswith("eq ") for c in sent))
b._inv_stale = False                                # the 'i' listing came in
b._taken_off["asked"] -= 2
b._rearm_after_taken_off(time.time())
check(f"wields the harder-hitting other weapon ({[c for c in sent if c.startswith('eq ')]})", f"eq {strong}" in sent)
check("not the one the game took off", "eq blades of balance" not in sent)
g.carrying = f"blades of balance, {weak}, {strong} (Weapon Hand), platemail (Torso)"
b._inv_stale = False
b._taken_off["asked"] -= 2
b._rearm_after_taken_off(time.time())
check("in hand now: done", b._taken_off is None and not alerts)

# nothing else to wield: stop and say so
sent.clear()
b.walking = True
g.carrying = "blades of balance, platemail (Torso)"
b.note_line("Your blades of balance has been removed.")
b._inv_stale = False
b._taken_off["asked"] -= 2
b._rearm_after_taken_off(time.time())
check(f"no other weapon: alert ({alerts[-1:]})", alerts and "No weapon in hand" in alerts[-1])
check("and the walk stops", not b.walking)

# not a weapon: left alone
alerts.clear(); sent.clear()
b.note_line("Your platemail has been removed.")
check("armour taken off: not this", getattr(b, "_taken_off", None) is None and "i" not in sent)
b.note_line("Tommy has been removed from your followers.")
check("a follower removed: not this", getattr(b, "_taken_off", None) is None)
# Dan, 12-19: "the right call … would have been the emerald-hilted rapier" — a quick magic rapier beats a slow
# non-magical club against baby red dragons (magic 1)
b.walking = False; alerts.clear(); sent.clear()
slow = next((x["name"] for x in w.gear.values() if int(x.get("ItemType") or -1) == 1 and not x.get("classes")
             and int((x.get("abils") or {}).get(28, 0) or 0) == 0 and int(x.get("Speed") or 0) >= 2200
             and int(x.get("Min") or 0) + int(x.get("Max") or 0) >= 20), None)
check(f"a slow, harder-hitting, non-magic weapon to compare ({slow})", slow is not None)
rec = w.identify_monster("baby red dragon")
from mudpilot.gamestate import RoomView
g.view = RoomView(name="Magma River, Dragon Nest", exits={"N"}, monsters=[("nasty baby red dragon", rec)])
g.carrying = f"blades of balance, {slow}, emerald-hilted rapier, platemail (Torso)"
b.note_line("Your blades of balance has been removed.")
b._inv_stale = False
b._taken_off["asked"] -= 2
b._rearm_after_taken_off(time.time())
check(f"picks the emerald-hilted rapier ({[c for c in sent if c.startswith('eq ')]})", "eq emerald-hilted rapier" in sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
