"""Bug hunt 2026-12-01 (gear_flap). Two ways the regen gear flapped on and off:
1. Our own spell mid-rest (Buddy's mihe, Miserable PVE's flux reroll) stood us up mid-loop: the 'keep the regen gear on'
   rule only held when not walking, and a loop is 'walking' the whole time — so the whole set came off and went back on
   a second later (Buddy 150 times in 20 h, PVE ~100, 12 commands a time for PVE's 5-item set).
2. Sitting down beside a lone crab (Min mobs 3): the regen set took off +max HP gear, the prompt's HP fell, that read as
   being hit, and it started a fight — fighting gear back on, *Combat Off* from the eq, sit, swap, again."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True; s._connected_at = time.time() - 100
s.log = lambda *a, **k: None
g, b = s.state, s.bot
st.save_quietly = lambda *a, **k: None

def rx(data):
    for segs in s.ansi.feed(data):
        s._line(segs)
    g.feed_partial(s.ansi.partial_text())

# 1. own spell mid-rest, mid-loop: the regen gear stays on
b._swap, b._swap_back, b._swap_rested = "rest", ["eq ruby necklace"], True
b.walking = True
g.resting, g.in_combat = False, False
b._last_spell_at = time.time() - 0.2
sent.clear()
check("own spell stood us up mid-loop: regen gear kept on", b._swap_tick([], False) is False and b._swap == "rest")
check(f"…nothing swapped ({sent})", not any(c.startswith(("eq ", "remove ")) for c in sent))
b._last_spell_at = time.time() - 5
check("rest broken for another reason (no spell of ours): gear back on",
      b._swap_tick([], False) is True and b._swap is None and "eq ruby necklace" in sent)
b._swap, b._swap_back, b._swap_rested = "rest", ["eq ruby necklace"], True
b._last_spell_at = time.time() - 0.2
sent.clear()
b._swap_tick([("ironshell crab", None)], False)
check("…but a monster in the room after our spell: gear back on", b._swap is None and "eq ruby necklace" in sent)
b.walking = False

# 2. our own eq / remove dropping HP isn't a hit
st.auto_combat, st.min_mobs, st.defend_out_of_range, st.auto_rest = True, 3, True, True
st.use_meditate, st.meditate_cmd, st.rest_below_ma, st.rest_until_ma = True, "medi", 60, 70
st.rest_below_hp, st.rest_until_hp = 60, 80
st.auto_regen_gear, st.auto_spells, st.auto_bless, st.smart_rest = False, False, False, False
rx("[HP=973/MA=328]:")
g.max_hp, g.max_ma = 1022, 760
rx("\r\nShoreline, Sandy Beach\r\nAlso here: ironshell crab.\r\nObvious exits: north, east, west, northwest\r\n"
   "[HP=973/MA=328]:")
for _ in range(3):
    b.tick()
rx("medi\r\nYou are now meditating.\r\n[HP=973/MA=328]: (Meditating) ")
b.tick()
sent.clear()
b.send("eq rainbow stone")                 # the regen set going on
rx("eq rainbow stone\r\n[HP=948/MA=328]:You have removed phoenix feather.\r\n[HP=948/MA=328]: (Meditating) ")
b._cool.clear()
for _ in range(2):
    b.tick()
check(f"HP drop from our own eq: no attack on the lone crab ({sent})",
      not any(c.startswith(("a ", "come", "att")) for c in sent))
# a real hit (no gear command lately) still counts
b._gear_cmd_at = time.time() - 10
sent.clear()
rx("The ironshell crab savagely snaps you for 36 damage!\r\n[HP=912/MA=328]:")
b._cool.clear()
for _ in range(2):
    b.tick()
check(f"a real hit afterwards: fights back ({sent})", any(c.startswith(("a ", "come", "att")) for c in sent))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
