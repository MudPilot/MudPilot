"""Report 12-22 (stock board, 0.8.308): "keeps getting lost in the slums … keep going to the slum warehouse". The
Warehouse Office (8/713) trap door up opens with a switch that TOGGLES it. Arriving with 'open trap door above', the
walk still sent 'pull switch' — that shut it, 'u' got "The door is closed!", and it fought slavers there over and
over. Now a door's room command isn't sent when the room shows that door open; shown closed, it still is."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

OFFICE, ROOF = (8, 713), (8, 714)

def run(closed):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Hog"; st.char_level = 31
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
    sent = []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): self.connected = False
    s.telnet = Tel(); s._entered = True
    b, w, g = s.bot, s.world, s.state
    from mudpilot.megamud_files import path_from_route
    r = w.route(OFFICE, ROOF, level=31)
    mp = path_from_route(w, OFFICE, r, name="Go to 8/714")
    g.candidates = [OFFICE]
    g.view = RoomView("Warehouse Office", {"W", "U"}, [], [], [], time.time(), set(closed))
    b.start_path(mp, loop=False, checked=True); b._goto_target = ROOF
    g.candidates = [OFFICE]
    sent.clear(); g.pending.clear(); b._expect_seq = None
    b.walk([], False)
    return mp, [x for x in sent if x]

mp, sent = run(())
check(f"the step has the switch ({mp.steps[0].pre})", any("switch" in c for c in (mp.steps[0].pre or [])))
check(f"trap door shown open: straight up, no switch ({sent})",
      not any("switch" in x for x in sent) and "u" in [x.lower() for x in sent])
mp, sent = run(("U",))
check(f"trap door shown closed: the switch goes out ({sent})", any("switch" in x for x in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
