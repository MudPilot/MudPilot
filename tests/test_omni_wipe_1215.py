"""Report 12-15 (omni party, White Corridor): a member back in at 12% HP after a low-HP hang-up counted as 100% (the
leader stepped on into a nanati sorceress), the follower's hang-up stayed off when the monster showed, a 'PVP Disabled'
realm banner switched 'This is a PvP realm' on (area spells held for the downed member), and a good NPC the game won't
let you attack ('turn off your evil warnings') was swung at every 3.5 s."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False

# 1. a member who just joined: HP unknown till a 'par' — the leader checks before stepping
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True; s.telnet = T(); s._entered = True
g = s.state
g.party = {"Miserable": {"hp": 100, "ma": 100, "t": time.time()}, "Dimebag": {"hp": 94, "ma": 86, "t": time.time()}}
g.note_text = getattr(g, "note_text", None)
s._line([("Tommy started to follow you.", Style())])
check("joined member's HP marked as a guess", (g.party.get("Tommy") or {}).get("guess"))
x = s.bot.x
x.leading = lambda: True
s.bot.waiting_off = lambda: False
st.party_wait_pct, st.party_check_secs = 70, 5
check("leader holds to check the party first", x.wait_for_party() and "Checking the party" in s.bot.status)
g.party["Tommy"] = {"class": "Mystic", "ma": 17, "hp": 12, "rank": "", "t": time.time(), "flags": ""}   # the 'par' row
x._stale_since = 0
check("…then waits for the 12% member to rest", x.wait_for_party() and "Tommy" in x.waiting_on)
# a member hit hard since the last 'par': check before moving (Dan, 12-15)
g.party["Dimebag"] = {"hp": 94, "ma": 86, "t": time.time()}
s._line([("The nanati deathweaver impales Dimebag for 5 damage!", Style())])
check("a small hit: no new check", not g.party["Dimebag"].get("guess"))
s._line([("Thin nanati sorceress fires an eldritch bolt at Dimebag for 74 damage!", Style())])
check("a big hit: Dimebag's HP is a guess till the next par", g.party["Dimebag"].get("guess"))
g.party["Tommy"]["hurt"] = 0
s._line([("Tommy punches nanati for 9 damage!", Style())])
check("a member's own swing isn't damage taken", not g.party["Tommy"].get("hurt"))
s._line([("Tommy is struck by a dark force for 40 damage!", Style())])
check("'is struck by … for N' counts", g.party["Tommy"].get("guess"))

# 2. back in under the hang-up line: a monster showing up hangs up again
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Tommy"
st2.hangup_low_hp, st2.hangup_hp_pct = True, 25
s2 = Session(st2); s2._no_log_file = True; s2.telnet = T()
hung = []
s2.safety.hangup = lambda why: hung.append(why)
g2 = s2.state
g2.max_hp, g2.hp = 204, 204; g2.max_hp_read = True
s2._connected_at = time.time(); s2._entered = True
s2.safety._was_in = False
g2.view = RoomView("White Corridor", {"N", "W"}, [], [], [], time.time())
time.sleep(0.01)
s2._line([("[HP=26/KAI=3]:", Style())]); s2.safety.tick()
check(f"back in at 13% to a clear room: stays ({hung})", not hung)
time.sleep(0.01)
g2.view = RoomView("White Corridor", {"S", "W"}, [("nanati sorceress", {"name": "nanati sorceress"})], [], [], time.time())
s2._line([("[HP=26/KAI=3]:", Style())]); s2.safety.tick()
check(f"…a monster shows up while still under the line: hangs up ({hung})", hung and "sorceress" in hung[0])
hung.clear()
s2.safety._was_in = False; s2.safety._hp_armed = True; s2.safety._hp_floor = None; s2.safety._hp_last = None
s2.safety._back_under_at = 0
g2.view = RoomView("White Corridor", {"N", "W"}, [], [], [], time.time())
s2._connected_at = time.time(); time.sleep(0.01)
s2._line([("[HP=26/KAI=3]:", Style())]); s2.safety.tick()
s2._line([("[HP=120/KAI=3]:", Style())]); s2.safety.tick()     # rested back over the line
time.sleep(0.01)
g2.view = RoomView("White Corridor", {"S"}, [("nanati", {"name": "nanati"})], [], [], time.time())
s2._line([("[HP=120/KAI=3]:", Style())]); s2.safety.tick()
check(f"back over the line: a monster is just a fight ({hung})", not hung)

# 3. 'PVP Disabled' banner: not a PvP realm, area spells not held for other players
st3 = config.Settings(); st3.save = lambda: None; st3.my_name = "Miserable"
s3 = Session(st3); s3._no_log_file = True; s3.telnet = T(); s3._entered = False
s3._line([(" PVP Disabled", Style())])
check("banner's 'PVP' isn't a PvP-only menu", "PVP" not in getattr(s3, "_menu_realms", set()))
check("…and it's noted as PvP off", getattr(s3, "pvp_off_seen", 0))
s3._entered = True
st3.pvp_realm = True
s3.state.party = {"Miserable": {}, "Dimebag": {}}
s3.state.view = RoomView("White Corridor", {"N"}, [], [], ["Tommy", "Dimebag"], time.time())
check(f"PvP-disabled realm: a downed member in the room doesn't stop area spells ({s3.bot.aoe_blocked()})",
      not s3.bot.aoe_blocked() or "Tommy" not in s3.bot.aoe_blocked())
s3._line([("Bob gossips: pvp is off", Style())])
s4 = Session(st3); s4._no_log_file = True; s4.telnet = T(); s4._entered = True
s4._line([("Bob gossips: pvp disabled", Style())])
check("chat about it doesn't count", not getattr(s4, "pvp_off_seen", 0))

# 4. 'turn off your evil warnings' — leave that one alone
st5 = config.Settings(); st5.save = lambda: None; st5.my_name = "Dimebag"; st5.attack_good = True
s5 = Session(st5); s5._no_log_file = True; s5.telnet = T(); s5._entered = True
b = s5.bot
dh = {"name": "Dhelvanen", "num": 132, "exp": 100, "hp": 10, "align": 4}
s5.state.view = RoomView("Luxurious Room", {"NE"}, [("Dhelvanen", dh)], [], [], time.time())
check("attack_good on: Dhelvanen is a target", [m for m, _r in b.attackable()] == ["Dhelvanen"])
b._attack_cmd = ("aa Dhelvanen", time.time())
b.note_line("To do this action, you must turn off your evil warnings.")
check("refused: Dhelvanen left alone", b.attackable() == [])

# 5. dangerous-fight opener after a bless: engage now, curse next round; an opener the game rejects is dropped
b.spell_ok = lambda *a, **k: True
b.s.spellbook.useless = lambda *a, **k: False
b.aoe_blocked = lambda: None
st5.danger_opener_spell = "disf"
mob = ("nanati bladesman", {"name": "nanati bladesman", "align": 1})
if b.s.spellbook.find("disf"):
    s5.state.in_combat = False
    b._dopen = None; b._danger_open_done = False
    b._last_spell_at = time.time()                 # 'armr' just went out
    b.slot_free = lambda: False
    sent = []; b.send = lambda c, *a, **k: sent.append(c)
    check(f"bless just cast: no opener this round, the attack goes ({sent})", b._danger_opener([mob], "60") is False and not sent)
    b.may_cast = lambda gap=None: True; b.slot_free = lambda: True; b._cool["dopen"] = 0
    check(f"…next round the curse goes ({sent})", b._danger_opener([mob], "60") is True and sent and sent[0].startswith("disf"))
    b.note_line("Your command had no effect.")
    b._dopen["sent"] = time.time()
    b.note_line("Your command had no effect.")
    b._dopen = None; sent.clear(); b._cool["dopen"] = 0
    check(f"twice 'no effect': disf left out ({sent})", b._danger_opener([mob], "60") is False and not sent)
else:
    print("PASS (no disf on this board — skipped)")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
