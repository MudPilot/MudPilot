"""Bug hunt 2026-12-06 (rbox_live), Revolution's side of the 12-05 evening trip through the Black Wasteland:
1. Feared by a terror beast, Revolution told Miserable '@wait (confused)'; the fear split the party, and the 'par' answer
   'You are not in a party at the present time.' wiped the 'we said @wait' flag. The confusion wore off 17 s later and no
   @ok ever went — Miserable sat on the @wait until its 2-minute lapse. Out of the party a MudPilot leader turns a
   non-member's @ok away, so it's said again once we're back in.
2. Revolution's HP regen is negative (gear HPRegen -75): a bare prompt 872 -> 869 with a monster in the room read as a
   hit, so in Miserable's Sneak by it attacked the fat wild dog / hordeling everyone was sneaking past."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, x = s.bot, s.state, s.bot.x
sent = []
s.send = lambda c, **k: sent.append(c)
x.send = lambda c, **k: sent.append(c)
b.walking = False
g.party = {"Miserable": {}, "Revolution": {}}
g.max_hp, g.hp = 950, 870

# 1. @wait (confused) -> party breaks -> 'not in a party' -> confusion wears off -> back in the party
x.ailments["confused"] = time.time()
x.full_tick()
check(f"confused in the party: @wait to Miserable ({sent})", any(c.startswith("/Miserable @wait") for c in sent))
sent.clear()
x.note_line("You are no longer following Miserable.")
g.party = {}
x.note_line("You are not in a party at the present time.")
x.ailments.pop("confused", None)                # 'confused gone (wore off)'
x.full_tick()
check(f"wore off while out of the party: @ok to Miserable anyway ({sent})", "/Miserable @ok" in sent)
sent.clear(); x.full_tick()
check(f"…not again while still out ({sent})", not any("@ok" in c for c in sent))
g.party = {"Miserable": {}, "Revolution": {}}   # Miserable came back and invited us
x.full_tick()
check(f"back in the party: the @ok again, so it counts ({sent})", "/Miserable @ok" in sent)
sent.clear(); x.full_tick(); x.full_tick()
check(f"…once ({sent})", not any("@ok" in c for c in sent))
# still confused when we're back in: a fresh @wait, not an @ok
x.ailments["confused"] = time.time(); x.full_tick(); sent.clear()
x.note_line("You are not in a party at the present time.")
g.party = {}
x.full_tick()
g.party = {"Miserable": {}, "Revolution": {}}
x.full_tick()
check(f"still confused when back in: @wait again, no @ok ({sent})",
      any(c.startswith("/Miserable @wait") for c in sent) and not any("@ok" in c for c in sent))
x.ailments.pop("confused", None); x.full_tick()
check(f"…then the @ok when it wears off ({sent})", "/Miserable @ok" in sent)
# an old owed @ok doesn't go to a party joined much later
sent.clear()
x._ok_owed = ("Miserable", time.time() - 600)
x._sent_wait = False
x.full_tick()
check(f"owed @ok older than 5 min is dropped ({sent})", not any("@ok" in c for c in sent))

# 2. a bare-prompt HP drop (negative regen) isn't a hit; one with a line that hurt us is
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, c): sent.append(c)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True; s._connected_at = time.time() - 100
s.log = lambda *a, **k: None
def rx(data):
    for segs in s.ansi.feed(data):
        s._line(segs)
    g.feed_partial(s.ansi.partial_text())
st.auto_combat, st.auto_rest, st.auto_spells, st.auto_bless = False, False, False, False
rx("[HP=872/MA=477]:")
rx("\r\nDarkwood Forest\r\nAlso here: Miserable*, fat wild dog.\r\nObvious exits: north, southeast\r\n[HP=872/MA=477]:")
b._attacked_at = 0.0
b._hurt_line_at = 0.0
for _ in range(2):
    b.tick()
rx("Sneaking...\r\n")
rx("[HP=869/MA=477]:[HP=869/MA=477]:")
b.tick()
check(f"negative-regen tick (bare prompt 872 -> 869): not being attacked (at={b._attacked_at})", b._attacked_at == 0.0)
# (Dan, 2026-12-09: our own heal line + a disease tick read as a hit — Revolution broke the party's Sneak by)
rx("You cast greater mend on Revolution, healing 44 damage!\r\n[HP=869/MA=470]:")
b.tick()
rx("[HP=867/MA=470]:")
b.tick()
check(f"our own heal line then a disease tick: not being attacked (at={b._attacked_at})", b._attacked_at == 0.0)
rx("A bolt of lightning strikes you for 12 damage!\r\n[HP=867/MA=470]:[HP=855/MA=470]:")
b.tick()
check(f"an HP drop with a line that hurt us: being attacked (at={b._attacked_at})", time.time() - b._attacked_at < 2)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
