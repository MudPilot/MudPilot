"""12-29 report (stock board, a Ninja with MA 0/0): every spell read sent 'pow' and got "You may not list your powers.
You are not KAI! You must list your spells." — Ninja is in KAI_CLASSES, but that board doesn't make it Kai. The refusal
is read: 'spells' from then on, asked once straight away."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
def mk():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Kai"
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
    s.telnet = Tel(); s._entered = True
    return s
def feed(s, t):
    s.state.feed_line([(t, Style())])

s = mk(); b, g = s.bot, s.state
g.char_class = "Ninja"
check("class Ninja, nothing heard yet: 'pow'", b.spell_list_cmd() == "pow")
feed(s, "You may not list your powers. You are not KAI! You must list your spells.")
check("refused 'pow' is noticed", getattr(g, "must_list_spells", False) and not getattr(g, "must_list_powers", False))
check("…and 'spells' from then on", b.spell_list_cmd() == "spells")
b._spells_asked = True                     # the first ('pow') read already went out
g.last_prompt = time.time(); g.in_combat = False; g.pending = []
s.telnet.sent.clear()
b.maybe_read_spells()
check(f"…asked again with 'spells' ({s.telnet.sent})", "spells" in s.telnet.sent and "pow" not in s.telnet.sent)
s.telnet.sent.clear(); b.maybe_read_spells()
check(f"…only once ({s.telnet.sent})", not s.telnet.sent)
b._spells_asked = False                    # a level-up re-read
g.last_prompt = time.time()
s.telnet.sent.clear(); b.maybe_read_spells()
check(f"a later re-read (level-up) still says 'spells' ({s.telnet.sent})", "spells" in s.telnet.sent and "pow" not in s.telnet.sent)

s = mk(); b, g = s.bot, s.state
feed(s, "You may not list your spells. You are KAI! You must list your powers.")
check("the Kai refusal isn't read as not-Kai", getattr(g, "must_list_powers", False) and not getattr(g, "must_list_spells", False))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
