"""Report 12-13 (cleric, level 25, following in a party):
  * party bless 'dfav' (no {name}) only ever cast on himself — divine favour targets 'you or a player', so a bare
    spell like that now goes to each member; party-wide spells ('gpro') still cast once.
  * weapon bless 'use warhammer' (black warhammer) was recast every 5 minutes while it lasts ~3: the cast matched
    another warhammer's spell (no duration) and 'Your weapon is blessed! (177s)' wasn't taken as a start line
    (only lines with 'you' were). The carried item wins now, and 'your' lines count."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.spells import spell_duration
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"; st.char_class = "Cleric"; st.char_level = 25
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.log = lambda m, *a, **k: None
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, x = s.bot, s.bot.x
b.log = lambda m, *a, **k: None
gs = s.state

# ---- party bless
gs.party = {"Qzyphus": {"t": time.time(), "hp": 100, "ma": 100}, "Grimor": {"t": time.time(), "hp": 100, "ma": 100}}
gs.in_combat = False
st.party_blesses = [{"cast": "dfav", "secs": 0, "enabled": True}]
b.slot_free = lambda: True
b.ready = lambda *a, **k: True
x.send = lambda c: sent.append(c)
sent.clear()
x.party_bless_tick()
check(f"bare 'dfav' party bless goes to the member ({sent})", sent == ["dfav Qzyphus"])
sent.clear()
x.party_bless_tick()
check("…and not again straight away", sent == [])
gpro = b.spell_for_cast("gpro")
if gpro and int(gpro.get("Targets") or 0) not in (2, 3):
    st.party_blesses = [{"cast": "gpro", "secs": 0, "enabled": True}]
    x._pblessed.clear(); sent.clear()
    x.party_bless_tick()
    check(f"party-wide 'gpro' still casts once ({sent})", sent == ["gpro"])
st.party_blesses = [{"cast": "dfav {name}", "secs": 0, "enabled": True}]
x._pblessed.clear(); sent.clear()
x.party_bless_tick()
check(f"'dfav {{name}}' unchanged ({sent})", sent == ["dfav Qzyphus"])


# ---- mana floors (report 12-13: "minimum mana (%) for blessing", party blesses falling back to it)
check("default: blesses hold below 25% mana, party blesses follow it", st.bless_min_mana_pct == 25 and
      st.party_bless_min_mana_pct == 0)
gs.max_ma = 100
x._pblessed = {}
gs.ma = 20; sent.clear(); x.party_bless_tick()
check(f"party bless at 20% mana with the 25% floor: held ({sent})", not sent)
st.party_bless_min_mana_pct = 10
x._pblessed = {}
sent.clear(); x.party_bless_tick()
check(f"party floor 10%: goes at 20% ({sent})", sent == ["dfav Qzyphus"])
st.bless_min_mana_pct = 50; st.party_bless_min_mana_pct = 0
x._pblessed = {}
gs.ma = 40; sent.clear(); x.party_bless_tick()
check(f"party floor 0 = your own 50%: held at 40% ({sent})", not sent)
gs.ma = 60; sent.clear(); x.party_bless_tick()
check(f"…goes at 60% ({sent})", sent == ["dfav Qzyphus"])
st.bless_min_mana_pct, st.party_bless_min_mana_pct = 25, 0

# ---- item bless: the carried warhammer's spell, and the 'Your weapon…' st line
w = s.world
gs.carrying = "golden chalice (Off-Hand), black warhammer (Weapon Hand), mine pass"
sp = b.spell_for_cast("use warhammer")
check(f"'use warhammer' = the carried black warhammer's spell ({sp and sp.get('Name')})",
      (sp or {}).get("Name") == "weapon major bless")
dur = spell_duration(sp, 25) or 180
rule = {"name": "weapon major bless (black warhammer)", "cast": "use warhammer", "every": 0, "enabled": True,
        "op": ">=", "value": 0, "equip_cmd": ""}
st.buffs = [rule]
b._buff_cast["use warhammer"] = time.time() - 3
b.note_line("Name: Grimor                          Lives/CP:      8/0")
b.note_line(f"Your weapon is blessed! ({dur - 3}s)")
check(f"start line learned from st ({rule.get('on_msg')!r})", rule.get("on_msg") == "Your weapon is blessed!")
need, why = b.buff_status(rule)
check(f"recast goes by its real length, not 5 minutes ({why})", not need and why.startswith("recast in"))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
