"""Dan, 2026-12-09: "mudpilot should be able to request @balance for bank balances… That'll let it know if the party
has money to help train". @balance reads 'bal' (accounts are per bank) and answers with each bank + the cash carried."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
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
s.state.wealth = 123456
check("@balance: asks the game ('bal'), answers when it's read", r.c_balance("Dimebag", "") is None and "bal" in sent)
for line in ["Your balance at Bank of Godfrey is:", "On deposit: 6074766 copper farthings [60,747.66 gold crowns]",
             "Your balance at Arlysia Bank is:", "On deposit: 100 copper farthings [1.00 gold crowns]"]:
    s.bot.note_line(line)
s.trips.bal_at = time.time() - 1; r._bal_waiting = [(w[0], w[1], time.time() - 3) for w in r._bal_waiting]
r._bal_tick()
check(f"…each bank and the cash carried ({replies})", replies and replies[0][0] == "Dimebag"
      and "Bank of Godfrey: 60,748 gold" in replies[0][1] and "Arlysia Bank: 1 gold" in replies[0][1]
      and "carrying 1,235 gold" in replies[0][1])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
