"""12-14, Dimebag (Priest): the leader's '@do grhe miser' answered "You have already cast a spell this round!" — that
was blamed on Dimebag's own armour cast a moment before, so armour was 'not up' and went out again every round
('Casting armr (wore off)' every 5 s) and the heal never landed. Now a spell the leader asks for is this round's spell:
a refusal is its own (the armour stays up), it's tried again next round, and our own buffs wait their turn."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b = s.bot
logs = []
b.log = lambda m, *a, **k: logs.append(m)
b._cmd_spell = lambda cmd, w: {"Name": w[0]} if w and w[0].lower() in ("grhe", "armr") else None
# our armour went up 3 s ago
b._buff_cast = {"armr": time.time() - 3}; b._buff_off = {}
b._last_spell_cmd = "armr"
s.remote._do_parts("Miserable", "grhe miser")
check("the leader's heal went out", "grhe miser" in s.telnet.sent)
check("it's this round's spell (our buffs wait)", b._last_spell_cmd == "grhe miser" and time.time() - b._last_spell_at < 1)
b.note_line("You have already cast a spell this round!")
check("the armour isn't blamed (still up)", not b._buff_off.get("armr"))
rc = b._remote_cast
check(f"the heal is tried again next round ({rc})", rc["tries"] == 1 and rc.get("retry_at"))
s.telnet.sent.clear()
rc["retry_at"] = time.time() - 0.1
b.paused = False
try:
    b.tick()
except Exception as ex:
    print("tick:", ex)
check(f"…and sent again ({s.telnet.sent[:3]}, {logs[-1:]})", "grhe miser" in s.telnet.sent)
# our own armour refused: still blamed as before
b._remote_cast = None
b._buff_cast = {"armr": time.time() - 1}; b._buff_off = {}
b._last_spell_cmd = "armr"
b.note_line("You have already cast a spell this round!")
check("our own armour refused: not up, retried (as before)", b._buff_off.get("armr"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
