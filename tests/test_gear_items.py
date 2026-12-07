"""Bug hunt 2026-12-06 (gear_items). Two ways the regen gear went wrong around a rest our own spell broke:
1. The 'own spell stood us up — keep the regen gear on' hold lasted 3 s, but sitting back down waits out its own 4 s
   gate: Miserable PVE (flux / chao / blur mid-meditate) took the whole set off at +3.0 s and sat straight back down
   in the fighting set ("inventory not read since the last gear change") — 48 of 156 broken rests in 30 h, Buddy
   (mihe) 6 of 6.
2. Switching rest type (meditate → rest) planned the rest set from the 'i' that still showed the meditate set: the
   faded shawl and onyx earrings were owed back as the "fighting gear" (PVE 12-05 22:34)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 65
st.save_quietly = lambda *a, **k: None
st.auto_regen_gear = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.log = lambda *a, **k: None
b, g = s.bot, s.state
sent = []
s.send = lambda c, from_bot=False: sent.append(c)

# 1. own spell, then the 4 s sit-down gate: the set stays on until we may sit again
b._swap, b._swap_back, b._swap_rested = "med", ["eq phoenix feather", "eq runed cape"], True
b.walking = True
g.resting, g.in_combat = False, False
now = time.time()
b._cool["rest"] = now - 3.8                  # 'medi' went 3.8 s ago
b._last_spell_at = now - 3.1                 # flux 3.1 s ago stood us up
sent.clear()
check("spell 3.1 s ago, sit-down gate still shut: regen gear kept on",
      b._swap_tick([], False) is False and b._swap == "med" and not sent)
b._cool["rest"] = now - 30                   # the gate's open (we could have sat down): rest really broken
check("…gate open and still not resting: fighting gear back on",
      b._swap_tick([], False) is True and b._swap is None and "eq phoenix feather" in sent)
b._swap, b._swap_back, b._swap_rested = "med", ["eq phoenix feather"], True
b._cool["rest"] = now - 1
b._last_spell_at = now - 9                   # long after the spell: not ours that stood us up
sent.clear()
check("no recent spell of ours: back on at once", b._swap_tick([], False) is True and "eq phoenix feather" in sent)
b._swap, b._swap_back, b._swap_rested = "med", ["eq phoenix feather"], True
b._last_spell_at = now - 3.5
b._cool["rest"] = now - 1
sent.clear()
b._swap_tick([("ironshell crab", None)], False)
check("…a monster here after our spell: back on", b._swap is None and "eq phoenix feather" in sent)
b.walking = False

# 2. meditate set on, switching to a rest: nothing planned from the stale 'i'
MED_ON = ("40 runic coins, golden headdress (Head), onyx earrings (Ears), mask of the farseer (Face), rainbow stone "
          "(Neck), faded shawl (Back), shining metallic robes (Torso), silver-threaded armwraps (Arms), ivory bracelet "
          "(Wrist), braided silver bracelet (Wrist), silver-runed mitts (Hands), platinum ring (Finger), tarnished band "
          "(Finger), sash of the arch wizard (Waist), simple sandals (Feet), rift staff (Weapon Hand), phoenix feather, "
          "white gold ring, sunstone wristband, runed cape, silversilk gloves, sparkling pendant, crimson earrings")
g.carrying = MED_ON
g.max_hp, g.hp, g.max_ma, g.ma = 1007, 820, 619, 200
b._inv_stale = False
b._swap = "med"
b._swap_back = ["eq phoenix feather", "remove braided silver bracelet", "eq sunstone wristband",
                "eq silversilk gloves", "eq crimson earrings", "eq runed cape"]
sent.clear()
b._begin_swap("rest")
check(f"switch to rest: the fighting set goes back ({sent[:6]})", "eq runed cape" in sent and "eq crimson earrings" in sent)
after = sent[sent.index("i") + 1:] if "i" in sent else sent
check(f"…and no rest set planned from the old 'i' ({after})",
      not any(c.startswith(("eq ", "remove ")) for c in after))
owed = list(getattr(b, "_swap_back", []) or [])
check(f"…the meditate set isn't owed back as 'fighting gear' ({owed})",
      not any("faded shawl" in c or "onyx earrings" in c or "rainbow stone" in c for c in owed))

# 3. a step in flight: don't sit down (regen set and all) in the room we're leaving
FIGHT_ON = MED_ON.replace("onyx earrings (Ears)", "crimson earrings (Ears)").replace("rainbow stone (Neck)",
                                                                                     "phoenix feather (Neck)")
b2 = b
b2._swap, b2._swap_back, b2._inv_stale = None, [], False
st.auto_rest, st.use_meditate, st.meditate_cmd, st.rest_cmd = True, True, "medi", "rest"
st.rest_below_ma, st.rest_until_ma, st.rest_below_hp, st.rest_until_hp = 60, 70, 60, 80
st.smart_rest = False
g.carrying = FIGHT_ON
g.max_hp, g.hp, g.max_ma, g.ma = 1007, 1000, 619, 250
g.resting = g.meditating = g.in_combat = False
b2.walking = True
b2._cool.clear()
g.pending.clear()
g.note_command("w")                          # the step just went
b2._step_sent_at = time.time()
sent.clear()
r = b2.should_rest([], False)
check(f"step in flight, mana under the line: waits to arrive ({sent})",
      r is True and "medi" not in sent and not any(c.startswith("eq ") for c in sent))
g.pending.clear()                            # arrived (room seen)
b2._cool.clear()
sent.clear()
b2.should_rest([], False)
check(f"…arrived: sits down now ({sent})", "medi" in sent)
b2.walking = False

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
