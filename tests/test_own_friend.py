"""0.8.227.10 (Dan: "when I say @friend flaming zombie does it make it friend for me too on MudPilot? if not I think it
should"). A monster attitude you say to the room (@friend / @neutral / @enemy <monster>) now counts for your own
character as well as the party; a telepath to one character ('/Revolution @friend …') doesn't."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
att = lambda: dict(st.monster_attitude or {})
s.send("@friend flaming zombie")
check(f"'@friend flaming zombie' typed: friend for you too ({att()})", att().get("flaming zombie") == "friend")
s.send(".@enemy flaming zombie")
check(f"'.@enemy …' (talk slow) too ({att()})", att().get("flaming zombie") == "enemy")
s.send("@friend off flaming zombie")
check(f"'@friend off …' back to default ({att()})", "flaming zombie" not in att())
s.send("/Revolution @friend flaming zombie")
check(f"a telepath to one character leaves yours alone ({att()})", "flaming zombie" not in att())
s.send("@friend flaming zombie", from_bot=True)
check("the bot's own relays don't count as you typing it", "flaming zombie" not in att())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
