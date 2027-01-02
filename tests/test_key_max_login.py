"""Report 01-02 (Grimor): "with auto get max 1 black star key i have ended up holding 8". Logged in to the gang house
with 7 on the floor and no 'i' read yet: it counted 0 each look and took one a look. A max rule now waits for the
inventory, and each "You took …" counts straight away."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None
st.my_name = "Tester"; st.auto_spells = False; st.auto_combat = False; st.auto_rest = False; st.auto_bless = False
st.loot_cash = True; st.auto_loot = True; st.loot_items = []
st.item_rules = ["black star key: get, max 1", "black diamond: get, max 50"]
s = Session(st)
s.bot._exp_st_tries = 3
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._want_connected = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
def look():
    sent.clear(); s.bot._looted_seq = -1; s.bot._loot_wait = None; s.bot._cool.pop("max_rule_inv", None); s.bot.loot()
s.state.max_hp = s.state.hp = 600; s.state.level = 25
s.state.set_room((1, 1))
ROOM = ("[HP=600/MA=300]:Orange House Room", "You notice 7 black star key, 2 black diamond here.",
        "Obvious exits: north, south")

feed(*ROOM)
look()
check(f"no inventory read yet: no black star key, asks 'i' ({sent})",
      not any("black star" in c for c in sent) and "i" in sent)

# the inventory: carrying nothing but keys — no black star key yet
feed("[HP=600/MA=300]:", "You are carrying nothing!", "You have the following keys: orange key.",
     "Wealth: 0 copper farthings", "Encumbrance: 100/2400 - None [4%]")
feed(*ROOM)
look()
check(f"read, none carried: one black star key ({sent})", sent.count("get black star key") == 1)
feed("[HP=600/MA=300]:You took black star key.")
check(f"the pickup counts straight away ({s.bot.carried_count('black star key')})",
      s.bot.carried_count("black star key") == 1)
feed("[HP=600/MA=300]:Orange House Room", "You notice 6 black star key here.", "Obvious exits: north, south")
look()
check(f"next look: no second key ({sent})", not any("black star" in c for c in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
