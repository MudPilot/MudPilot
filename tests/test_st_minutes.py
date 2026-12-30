"""(Revolution's priest, 2026-12-30) halo/aura had been learned as lasting 16-17 s and were recast every 5 s all day:
Paradigm's 'st' shows long blesses only to the minute ("A halo appears over your head! (7m)"), and those lines
weren't read, so the wrong lengths were never corrected. Minute lines now relearn the length and line the recast up."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
s = Session(st)
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b = s.bot
st.char_level = 63
st.bless_margin_secs = 15
halo = {"name": "halo", "cast": "halo", "on_msg": "A halo appears over your head!", "secs": 16, "secs_level": 63}
aura = {"name": "aura", "cast": "aura", "on_msg": "You feel safe from evil!", "secs": 17, "secs_level": 63}
bast = {"name": "bast", "cast": "bast", "on_msg": "You are surrounded in a silvery aura!"}
st.buffs = [halo, aura, bast]
need, why = b.buff_status(halo)
b._buff_cast["halo"] = time.time() - 20
need, why = b.buff_status(halo)
check(f"the report's state: halo due again 20 s after casting ({why})", need)
ST = ["Name: Revolution                      Lives/CP:      8/0",
      "Willpower: 60     Charm:   60          MagicRes:       82",
      "You are surrounded in a silvery aura! (231s)", "You feel safe from evil! (6m)",
      "A halo appears over your head! (7m)"]
now = time.time()
b._buff_cast["halo"] = now - 4
b._buff_cast["aura"] = now - 9
b._buff_cast["bast"] = now - 30 - 5                   # older than 30 s: nothing to learn
for l in ST:
    b.note_line(l)
check(f"halo relearned from '(7m)' ({b.learned_duration(halo)})", 420 <= (b.learned_duration(halo) or 0) <= 430)
check(f"aura relearned from '(6m)' ({b.learned_duration(aura)})", 360 <= (b.learned_duration(aura) or 0) <= 375)
for bl in (halo, aura):
    need, why = b.buff_status(bl)
    check(f"{bl['name']} not due again for minutes ({why})", not need and why.startswith("recast in") and
          int(why.split()[2].rstrip("s")) > 300)
# a length that already fits the minute isn't relearned every reading
halo["secs"] = 455
b._buff_cast["halo"] = time.time() - 4
b._st_read = time.time()
b.note_line("A halo appears over your head! (7m)")
check(f"a known length inside the minute is kept ({halo['secs']})", halo["secs"] == 455)
# seconds lines still work as before
b._buff_cast["bast"] = time.time() - 3
b._st_read = time.time()
b.note_line("You are surrounded in a silvery aura! (264s)")
check(f"seconds lines still learn ({b.learned_duration(bast)})", b.learned_duration(bast) in (267, 268))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
