"""Revolution, 12-26: "Form of the dragon casts repeatedly like it doesn't recognise the message" (Evolution).
1) MME's 'dfrm' (#839) lasts 1 round; its textblock casts #858 — the real form, 300 rounds. The 3-second length made a
   10-second recast. 2) Casting it in dragon form prints "The spirit of the dragon has left your body!" before
   "…inhabits your body!" — read as ours wearing off, it was recast every 5 s."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Evolution"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b = s.bot
b.log = lambda m, *a, **k: None
sp = s.world.spells[839]
fx = s.world.effect_spell(sp)
check(f"dfrm's effect is #858, 300 rounds ({fx.get('Number')}, {fx.get('Dur')})", fx.get("Number") == 858)
b.spell_for_cast = lambda c: sp if c == "dfrm" else None
rule = {"name": "dfrm", "cast": "dfrm", "enabled": True,
        "off_msg": "The spirit of the dragon has left your body!"}
st.buffs = [rule]
ar = b.auto_recast(rule)
check(f"recast after ~15 min, not 10 s ({ar})", ar and ar > 800)
check("a normal bless keeps its own length", s.world.effect_spell(s.world.spells[858]) is s.world.spells[858])

b._buff_cast["dfrm"] = time.time()
b.note_line("The spirit of the dragon has left your body!")
need, why = b.buff_status(rule)
check(f"the old form ending as ours goes up: still up ({need}, {why})", need is False)
b._buff_cast["dfrm"] = time.time() - 60
b.note_line("The spirit of the dragon has left your body!")
need, why = b.buff_status(rule)
check(f"…a minute on: worn off, recast ({need}, {why})", need is True and why == "wore off")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
