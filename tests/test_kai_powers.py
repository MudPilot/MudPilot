"""12-13 (Dan: "mystics have to list spells by typing pow"): a Kai class asks with 'pow', and a refused 'spells'
("You may not list your spells. You are KAI! You must list your powers.") is answered with 'pow' once."""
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
check("a caster asks with 'spells'", b.spell_list_cmd() == "spells")
feed(s, "[HP=160/KAI=15]:")
check("KAI= in the prompt: 'pow'", b.spell_list_cmd() == "pow")

s = mk(); b, g = s.bot, s.state
g.char_class = "Mystic"
check("class Mystic: 'pow'", b.spell_list_cmd() == "pow")

s = mk(); b, g = s.bot, s.state
feed(s, "You may not list your spells. You are KAI! You must list your powers.")
check("refused 'spells' is noticed", getattr(g, "must_list_powers", False))
g.last_prompt = time.time(); g.in_combat = False; g.pending = []
s.telnet.sent.clear()
b.maybe_read_spells()
check(f"…and answered with 'pow' ({s.telnet.sent})", "pow" in s.telnet.sent)
s.telnet.sent.clear(); b.maybe_read_spells()
check("…only once", "pow" not in s.telnet.sent)
for t in ["You have the following powers:", "Level Kai  Short Spell Name",
          "  2   1    swan  way of the swan               ", "  5   3    tige  way of the tiger              "]:
    feed(s, t)
s.state.feed_prompt("[HP=160/KAI=15]:") if hasattr(s.state, "feed_prompt") else feed(s, "[HP=160/KAI=15]:")
ks = [str(x).lower() for x in (g.known_spells or [])]
check(f"the powers list is read ({ks})", any("tige" in k or "tiger" in k for k in ks))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
