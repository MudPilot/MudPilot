"""Bug hunt 2026-11-29 (Revolution's box, the Copse): "A copsewight thunders in from the west!" comes just before the
room display that already lists it — the look it asked for held the first cast ~0.3 s in 1,987 of 2,226 fights.
An arrival before the room display: no extra look. An arrival after it (a real newcomer): still look. Our own party
walking in (even with a prompt glued in front): no look. Other reasons to look (Combat Off) are left alone."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Evolution"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, *a, **k: None
g = s.state
g.party = {"Evolution": {}, "Revolution": {}}

def rx(data):
    for segs in s.ansi.feed(data):
        s._line(segs)
    g.feed_partial(s.ansi.partial_text())

E = "\u001b"
P = f"{E}[79D{E}[K{E}[0;37m[HP={E}[0;37m740{E}[0;37m/MA={E}[0;37m460{E}[0;37m]:"
ROOM = (f"{E}[0m{E}[79D{E}[K{E}[1;36mSwamp of Tharollok, Hidden Copse\r\n{E}[0;35mAlso here: {E}[1;35mfierce copsewight"
        f"{E}[0;35m.\r\n{E}[0;32mObvious exits: east, west, northeast\r\n" + P)
THUNDER = f"{E}[0m{E}[79D{E}[K{E}[0m{E}[79D{E}[K{E}[1;33mA fierce copsewight{E}[0;32m thunders in from the east!\r\n"

# 1. the real Evolution trace (2026-11-30, rx 134): arrival, prompt, room display — one batch
g.need_refresh = False
rx(THUNDER + P + ROOM)
check("arrival before the room display (one batch): no extra look", not g.need_refresh)
check("…and the copsewight is on the room's list", any("copsewight" in w for w, _r in g.view.monsters))

# 2. same, split over two batches (rx 33 / 34)
g.need_refresh = False
rx(THUNDER + P)
check("arrival alone: look wanted", g.need_refresh)
rx(ROOM)
check("…the room display after it answers it", not g.need_refresh)

# 3. a real newcomer after the display: still look
g.need_refresh = False
rx(ROOM)
rx(f"{E}[0m{E}[79D{E}[K{E}[1;33mA large copsewight{E}[0;32m thunders in from the west!\r\n" + P)
check("arrival after the room display: look kept", g.need_refresh)

# 4. our own follower, prompt glued in front (rx 156), and the bare text with the prompt left on
g.need_refresh = False
rx(ROOM)
rx(f"{E}[0m{E}[79D{E}[K{E}[1;31mRevolution {E}[0;32mwalks into the room from the west.{E}[0m\r\n")
check("Revolution walking in (after a prompt): no look", not g.need_refresh)
g._scan_misc("[HP=740/MA=476]:Revolution walks into the room from the southeast.")
check("'[HP=..]:Revolution walks into the room' read straight: no look", not g.need_refresh)
g._scan_misc("[HP=740/MA=476]:Zed walks into the room from the southeast.")
check("…someone else after a prompt: look", g.need_refresh)

# 5. other reasons to look aren't dropped by a room display
g.need_refresh = False
rx(f"{E}[0;37m*Combat Off*\r\n" + P)
check("Combat Off: look wanted", g.need_refresh)
rx(THUNDER + P + ROOM)
check("…an arrival + display after it doesn't drop it", g.need_refresh)
g.need_refresh = False
rx(THUNDER + P)
g.need_refresh = True                 # (something else asks for a look after the arrival line)
rx(ROOM)
check("arrival, then another reason to look, then the display: look kept", g.need_refresh)

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
