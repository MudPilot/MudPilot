"""Hunt 12-20 (live_pve): Buddy, Hill trolls loop, 2026-12-20 04:55 — on a board whose Enter shows only the prompt,
the bot's looks go out as 'l' and a second one within 3 s is dropped. A look went out and was answered (two hill
trolls), then the kill + *Combat Off* a second later wiped the list and asked again: that look was dropped, nothing
answered, and 2.5 s later he walked on with the nasty hill troll still in the room (it followed, 'too scared to
flee', resync, ~5 s lost ~10× a night). A look is only dropped while the last one is still unanswered."""
import os, sys, queue
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Buddy"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = queue.Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = Tel()
s._entered = True
st.look_not_enter = True                         # (12-31: the setting, no longer learned)

def feed(text):
    s.telnet.events.put(("data", text)); s.poll()

ROOM = ("Rugged Plateau\r\nAlso here: fierce hill troll, nasty hill troll.\r\n"
        "Obvious exits: northwest, southeast\r\n[HP=930/MA=136]:")
s.send("", from_bot=True)                       # the bot's look (goes out as 'l')
check(f"first look goes out as 'l' ({sent})", sent[-1:] == ["l"])
n0 = len(sent)
s.send("", from_bot=True)                       # asked again before the answer: same look, dropped
check("a second look while the first is unanswered is dropped", len(sent) == n0)
feed(ROOM + "\r\n")
check(f"room read ({[m[0] for m in s.state.view.monsters]})", len(s.state.view.monsters) == 2)
feed("Its limbs stiffen as the troll falls like a hewn tree!\r\n[HP=930/MA=136]:You gain 9250 experience.\r\n"
     "[HP=930/MA=136]:*Combat Off*\r\n[HP=930/MA=136]:")
s.send("", from_bot=True)                       # the kill's look, 1 s after the first: its answer is in, so ask
check(f"a look after the last one was answered goes out ({sent[n0:]})", "l" in sent[n0:])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
