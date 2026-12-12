"""Dan, 2026-12-11: "need to add a @get-all and an @equip-all". @get-all picks up the floor (not copper / silver),
@equip-all puts back on what it last wore that's in the pack."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Miserable"
s = Session(cfg); s._no_log_file = True
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = Tel(); s._entered = True
sent, replies = [], []
s.send = lambda c, *a, **k: sent.append(c)
s.bot.send = lambda c, *a, **k: sent.append(c)
s.log = s.bot.log = lambda *a, **k: None
r = s.remote
r.reply = lambda ch, who, msg: replies.append((who, msg))
r._channel = "tele"
check("both are known @ commands", "@get-all" in __import__("mudpilot.remote", fromlist=["x"]).COMMANDS
      and "@equip-all" in __import__("mudpilot.remote", fromlist=["x"]).COMMANDS)

s.state.view = None
check("@get-all, nothing seen: says so", "nothing" in (r.c_get_all("Tommy", "") or ""))
s.state.view = RoomView("Ancient Crypt", {"N"}, [], [(1, "fine broadsword"), (2, "silk gloves"), (40, "copper farthings"),
                                                   (5, "gold crowns")])
out = r.c_get_all("Tommy", "")
check(f"@get-all: each item, both gloves, the gold, not the copper ({sent})",
      sent.count("get fine broadsword") == 1 and sent.count("get silk gloves") == 2 and "get 5 gold crowns" in sent
      and not any("copper" in x for x in sent) and sent[-1] == "i" and out)

sent.clear(); replies.clear()
cfg.last_worn = ["silk robe", "silk gloves", "platinum mace"]
check("@equip-all: reads 'i' first", r.c_equip_all("Tommy", "") is None and sent == ["i"])
s.state.carrying = "silk robe (Torso), silk gloves, platinum mace, fine broadsword"
s.state.inv_seq = getattr(s.state, "inv_seq", 0) + 1
r.inv_answer()
check(f"…then puts on what it wore that's in the pack ({sent}, {replies})",
      "eq silk gloves" in sent and "eq platinum mace" in sent and "eq silk robe" not in sent
      and "eq fine broadsword" not in sent and replies and "putting" in replies[0][1])
sent.clear(); replies.clear()
s.state.carrying = "silk robe (Torso), silk gloves (Hands), platinum mace (Weapon Hand)"
r.c_equip_all("Tommy", ""); r.inv_answer()
check(f"…all on already: says so ({replies})", replies and "nothing" in replies[0][1] and not any(x.startswith("eq ") for x in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
