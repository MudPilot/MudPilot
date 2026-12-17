"""Bug hunt 2026-11-29, deaths. (1) a follower whose own line drops asks its leader back once it's in again, and a
leader that gave up looking for a dropped member still invites them on "X just entered the Realm."; (2) no naked
hang-up after a death (the gear is on the corpse); (3) our own death isn't a boss kill; (7) a set Area spell that
can't hurt the room (lightning heals storm giants) isn't cast when there's no other area spell — the single-target
spell is."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False

def session(name, **kw):
    st = config.Settings(); st.save = lambda: None; st.my_name = name
    for k, v in kw.items():
        setattr(st, k, v)
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    s.telnet = T()
    s.bosses.save = lambda: None
    s.sent, s.logs = [], []
    s.send = lambda c, from_bot=False, **k: s.sent.append(c)
    s.log = lambda m, *a, **k: s.logs.append(m)
    s.notify.send = lambda *a, **k: None
    return s

# ---- 1a. follower: our own line drops, then we're back in — ask the leader we followed
s = session("Buddy")
s._want_connected = True
s.bot.x._following = "Evolution"
s._on_closed("WinError 10060")
s.bot.x._following = None                            # ("You are not in a party at the present time." once back in)
s._back_in()
rj = getattr(s, "_rejoin", None) or {}
check(f"follower back in after a drop: rejoins Evolution ({rj})", rj.get("leader") == "Evolution" and rj.get("no_rego"))
# …not after a death (nothing walks by itself), and not when you disconnected on purpose
s2 = session("Buddy")
s2._want_connected = True
s2.bot.x._following = "Evolution"
s2._on_closed("dropped")
s2.bot.dead_hold = time.time()
s2._back_in()
check("dead: no rejoin", not getattr(s2, "_rejoin", None))
s3 = session("Buddy")
s3._want_connected = False
s3.bot.x._following = "Evolution"
s3._on_closed("Disconnect")
s3._back_in()
check("you disconnected: no rejoin", not getattr(s3, "_rejoin", None))
# a second drop before the first one's back in (no longer following by then) keeps who the leader was
s4 = session("Buddy")
s4._want_connected = True
s4.bot.x._following = "Evolution"
s4._on_closed("dropped")
s4.bot.x._following = None
s4._on_closed("dropped again")
s4._back_in()
check("dropped twice: still rejoins Evolution", (getattr(s4, "_rejoin", None) or {}).get("leader") == "Evolution")

# ---- 1b. leader: the search gives up before Buddy's back in — his "just entered the Realm" still fetches him
s = session("Evolution", party_comeback=True)
cb, g, b = s.comeback, s.state, s.bot
b.goto = lambda room, then=None, **k: True
g.party = {"Evolution": {}}
cb.missing = {"Buddy": {"why": "left behind", "t": time.time()}}
cb.fetch = {"name": "Buddy", "phase": "asked", "room": None, "back": None, "t": time.time() - 31, "searched": 1}
cb.tick()
check(f"gave up looking: Buddy kept noted ({cb.missing})", not cb.fetch and (cb.missing.get("Buddy") or {}).get("why") == "lost")
check("…and that doesn't hold the walk", cb.holding() is None)
g.party = {}                                         # (the party broke up when the last member went)
s.sent.clear()
cb.feed_line("Buddy just entered the Realm.")
check(f"Buddy back in: @where and fetch ({s.sent})", "/Buddy @where" in s.sent and cb.fetch and cb.fetch["name"] == "Buddy")
# a found member is still forgotten as before
cb.missing, cb.fetch = {"Buddy": {"why": "dropped", "t": time.time()}}, {"name": "Buddy", "phase": "invited",
                                                                         "room": None, "back": None, "t": time.time()}
g.party = {"Evolution": {}, "Buddy": {"t": time.time()}}
cb.tick()
check(f"found and back in the party: forgotten ({cb.missing})", not cb.fetch and "Buddy" not in cb.missing)
# lost too long ago: not fetched
cb.missing = {"Buddy": {"why": "lost", "t": time.time() - cb.AWAY_SECS - 5}}
g.party = {"Evolution": {}}
s.sent.clear()
cb.feed_line("Buddy just entered the Realm.")
check(f"lost over 15 min ago: not fetched ({s.sent})", not s.sent and not cb.fetch)

# ---- 2. naked after a death: no hang-up; naked with no death behind it: hang up
s = session("MiserablePVE", hangup_if_naked=True, hangup_low_hp=False)
hung = []
s.safety.hangup = lambda why: hung.append(why)
g = s.state
s.safety.tick()                                     # (the first tick only notes the inventory count)
g.carrying, g.inv_seq = "skull mask (Face), vortex staff (Weapon Hand)", g.inv_seq + 1
s.safety.tick()                                     # (12-10: seen in gear first — naked only counts after that)
s.bot.dead_hold = time.time()
g.carrying, g.inv_seq = "rope and grapple, 3 gold crowns", g.inv_seq + 1
s.safety.tick()
check(f"dead, naked: no hang-up ({hung})", not hung and any("Naked after a death" in l for l in s.logs))
s.bot.dead_hold = 0                                  # Rego'd for the corpse walk: still within the hour
s.bot._death_at = time.time() - 600
g.inv_seq += 1
s.safety.tick()
check(f"walking back to the corpse: no hang-up ({hung})", not hung)
s.bot._death_at = 0
g.inv_seq += 1
s.safety.tick()
check(f"naked with no death: hangs up ({hung})", hung and "naked" in hung[0])

# ---- 3. our own death after the hydra heads' exp isn't a hydra kill
s = session("MiserablePVE")
g, w = s.state, s.world
hydra = next(m for m in w.monsters.values() if m["name"] == "hydra")
s.bosses.data = {}
CAVE, TEMPLE = (5, 100), (1, 2)
g.candidates = [CAVE]
g.view = RoomView("Limestone Caverns", {"N"}, [("hydra", hydra)], [], [], time.time())
s.bosses.on_exp(5000)
s.bot.on_death()
g.candidates, g.in_combat = [TEMPLE], False
g.view = RoomView("Temple", {"N"}, [], [], [], time.time())
s.bosses.on_room(g)
check(f"died after the heads' exp: no hydra kill ({s.bosses.data.get(str(hydra['num']))})",
      not (s.bosses.data.get(str(hydra["num"])) or {}).get("dead_since"))
# no death, but moved off (fled / teleported): no kill either
g.candidates = [CAVE]
g.view = RoomView("Limestone Caverns", {"N"}, [("hydra", hydra)], [], [], time.time())
s.bosses.on_exp(5000)
g.candidates = [TEMPLE]
g.view = RoomView("Temple", {"N"}, [], [], [], time.time())
s.bosses.on_room(g)
check("left the room: no hydra kill", not (s.bosses.data.get(str(hydra["num"])) or {}).get("dead_since"))
# the real thing: exp, then the hydra gone from the same room
g.candidates = [CAVE]
g.view = RoomView("Limestone Caverns", {"N"}, [("hydra", hydra)], [], [], time.time())
s.bosses.on_exp(700000)                       # (a party's share of 2,000,000 — 0.8.267 wants at least a tenth)
g.view = RoomView("Limestone Caverns", {"N"}, [], [], [], time.time())
s.bosses.on_room(g)
check("killed in the room: recorded", (s.bosses.data.get(str(hydra["num"])) or {}).get("dead_since"))

# ---- 7. storm giants ×3, a mage who knows only chain lightning (heals them) and comet: comet
s = session("MiserablePVE", auto_combat=True, auto_nuke=True, multi_spell="chai", use_area_min=True,
            multi_min_mobs=3, aoe_safety=False, attack_spells=["come"],
            known_spell_rows=[["chai", "chain lightning", -1, -1], ["come", "comet", -1, -1]],
            known_spells=["chai", "come"], char_class="Mage", char_level=55)
b, g, w = s.bot, s.state, s.world
g.char_class = "Mage"
g.level, g.max_hp, g.hp, g.max_ma, g.ma = 55, 900, 900, 500, 500
b.x.may_cast_attack = lambda: True
sent = []
b.send = lambda c, *a, **k: sent.append(c)
def fight(n, mon):
    sent.clear(); b._cool.pop("cast", None); g.in_combat = False; b._area_armed = 0
    b.note_line("*Combat Off*")
    b.fight([(mon["name"], dict(mon)) for _ in range(n)])
    return list(sent)
giant = next(m for m in w.monsters.values() if m["name"] == "storm giant")
out = fight(3, giant)
check(f"3 storm giants: comet, not chain lightning ({out})", out and out[0].startswith("come ") and
      not any(c.split()[0] == "chai" for c in out))
other = next(m for m in w.monsters.values() if m["name"] == "drooling geist")
out = fight(3, other)
check(f"3 geists (lightning works): chain lightning as before ({out})", out[:1] == ["chai"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
