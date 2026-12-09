"""Dan, 2026-12-08 (Miserable on Omniverse): 'You attempt to cast starlight, but fail.' left him 20 s in the dark (the
light cooldown) before the next try. A fizzle of our own light spell now retries about a round later; another
spell's fizzle, or one long after the light went out, leaves the cooldown alone."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
sent = []
s.log = lambda *a, **k: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b = s.bot
b.send = lambda c, *a, **k: sent.append(c)
st.auto_light, st.light_cmd = True, "star"
b.spell_for_cast = lambda cmd: {"Name": "starlight"} if cmd == "star" else {"Name": "magic missile"}

def lit(ago):
    b._cool["light"] = time.time() - ago
    b._lit_at = time.time() - ago

lit(0.2)
b.note_line("You attempt to cast starlight, but fail.")
left = 20 - (time.time() - b._cool["light"])
check(f"starlight fizzled: retry in ~{left:.1f} s, not 20", 1.5 < left <= b.LIGHT_RETRY + 0.1)
check("…and the 'light ahead' 90 s wait is reset", not b._lit_at)
check("…ready again once that's up", not b.ready("light", 20) and (b._cool.__setitem__("light", time.time() - 20) or True))

lit(0.2)
b.note_line("You attempt to cast magic missile, but fail.")
check("another spell fizzled: cooldown left alone", 20 - (time.time() - b._cool["light"]) > 19)

lit(30)
b.note_line("You attempt to cast starlight, but fail.")
check("a fizzle long after the light was sent: left alone", b._lit_at and time.time() - b._lit_at > 29)

st.light_cmd = ""
lit(0.2)
b.note_line("You attempt to cast starlight, but fail.")
check("no light command: left alone", 20 - (time.time() - b._cool["light"]) > 19)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
