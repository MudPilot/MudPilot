"""'@sys on' / '@sys off' (Dan, 12-21): the low-HP 'sys goto' escape switch from a party member — off = hang up and
come back instead. 'bg @sys off' (gangpath) sets every member at once. Needs the settings permission."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"
st.sys_gotos, st.sys_goto_cmds, st.sys_goto_escape = True, "sil", True
st.remote_players = {"Miserable": ["query", "move", "settings"], "Buddy": ["query", "move"]}
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
def feed(l):
    s.remote._recent.clear(); sent.clear(); s._line([(l, Style())])

feed("Miserable telepaths: @sys off")
check(f"@sys off -> escape off ({sent})", st.sys_goto_escape is False and any("hang up" in x for x in sent))
feed("Miserable telepaths: @sys")
check(f"@sys alone reports ({sent})", any("hang up and come back" in x for x in sent))
feed("Miserable telepaths: @sys on")
check(f"@sys on -> escape back ({sent})", st.sys_goto_escape is True and any("sys goto out" in x for x in sent))
feed("Buddy telepaths: @sys off")
check(f"no settings permission: refused ({sent})", st.sys_goto_escape is True)
feed('Miserable says "@sys off"')
check(f"local chat ('say @sys off') works ({sent})", st.sys_goto_escape is False)
st.sys_goto_escape = True
feed("Miserable telepaths: @sys maybe")
check(f"bad word: says how ({sent})", any("@sys on" in x for x in sent) and st.sys_goto_escape is True)
# typed in your own window (said in the room): your own switch changes too
st.sys_goto_escape = True
s._entered = True
s.send("@sys off")
check("typed '@sys off': this character's escape off too", st.sys_goto_escape is False)
s.send("say @sys on")
check("typed 'say @sys on': back on", st.sys_goto_escape is True)
s.send("/Tommy @sys off")
check("a telepath to one member doesn't change yours", st.sys_goto_escape is True)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
