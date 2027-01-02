"""Report 2026-12-11: "still collecting black star keys when set to get max 1 (up to 5 now)".
Keys are listed on their own inventory line ("You have the following keys: orange key, 3 black star key, wire key."),
not in "You are carrying", so an item rule's 'max N' always counted 0 keys and picked up one more every look."""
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
    sent.clear(); s.bot._looted_seq = -1; s.bot._loot_wait = None; s.bot.loot()
s.state.max_hp = s.state.hp = 600; s.state.level = 25
s.state.set_room((1, 1))

# no key yet: picks one up
s.state.carrying = "woodland robes (Worn)"; s.state.keys = "orange key, wire key"
s.state.inv_at = time.time()           # (an inventory read already: 01-02 waits for one before a max rule)
feed("[HP=600/MA=300]:Town Gates", "You notice 8 black star key, 2 black diamond here.", "Obvious exits: north, south")
look()
check(f"none carried: picks up one black star key ({sent})", "get black star key" in sent)

# the real inventory listing: keys on their own line
feed("[HP=600/MA=300]:", "You are carrying woodland robes (Worn)",
     "You have the following keys: orange key, black star key, wire key.", "Wealth: 0 copper farthings",
     "Encumbrance: 100/2400 - None [4%]")
check(f"keys line read ({s.state.keys!r})", "black star key" in (s.state.keys or ""))
check(f"carried_count counts keys ({s.bot.carried_count('black star key')})",
      s.bot.carried_count("black star key") == 1)
feed("[HP=600/MA=300]:Town Gates", "You notice 7 black star key, 2 black diamond here.", "Obvious exits: north, south")
look()
check(f"has one (max 1): no more black star keys ({sent})", not any("black star" in c for c in sent))
check(f"other rules still work: black diamonds picked up ({sent})", any("black diamond" in c for c in sent))

# plural count on the keys line
s.state.keys = "orange key, 3 black star keys, wire key"
check(f"'3 black star keys' counts 3 ({s.bot.carried_count('black star key')})",
      s.bot.carried_count("black star key") == 3)
look()
check(f"over the max: still none picked up ({sent})", not any("black star" in c for c in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
