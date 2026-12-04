"""Grimor, 2026-12-03: "showing bless active after failed cast (bles)". 'You attempt to cast bless, but fail.' left the
bless counted as cast: with a learned length the panel said 'recast in 223s'. A fizzle = not up."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st); s._no_log_file = True
b = s.bot
b.log = lambda m, *a, **k: None
rule = {"name": "Bless", "cast": "bles", "every": 220, "enabled": True}
b.spell_for_cast = lambda c: {"Name": "bless"} if c == "bles" else None

b._buff_cast["bles"] = time.time()
check(f"just cast: counted up ({b.buff_status(rule)})", b.buff_status(rule)[0] is False)
b.note_line("You attempt to cast bless, but fail.")
need, why = b.buff_status(rule)
check(f"fizzled: not up, recast ({need}, {why})", need is True and "recast in" not in why)

# another spell fizzling right after the bless went out doesn't knock the bless off
b._buff_off.clear()
b._buff_cast["bles"] = time.time()
b.note_line("You attempt to cast magic missile, but fail.")
check(f"a different spell's fizzle: bless still up ({b.buff_status(rule)})", b.buff_status(rule)[0] is False)

# a successful cast clears it again (the cast path pops _buff_off); an old fizzle long after doesn't count
b._buff_off.clear()
b._buff_cast["bles"] = time.time() - 30
b.note_line("You attempt to cast bless, but fail.")
check("a fizzle 30 s after the cast isn't this cast's", b.buff_status(rule)[0] is False)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
