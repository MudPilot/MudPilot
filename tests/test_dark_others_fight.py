"""Dan, 12-20 (Tank in the Dark Cave): "he should attack in the dark too i feel like he see's the cave worm swingin
continuously and even hitting the other player here". And his Light switch went off every time a walk started or
stopped (the Auto-mode defaults had it off) — Light isn't a mode default any more."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tank"; st.board = "Stock"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = Tel(); s._entered = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
g = s.state
g.candidates = [(1, 866)]
feed("The room is very dark - you can't see anything")
feed("The cave worm lunges at Runthing, but he dodges out of the way!")
names = [n for n, _r in (g.view.monsters if g.view else [])]
check(f"dark: a monster on another player is in the room ({names})", any("cave worm" in n for n in names))
feed("Dark Cave", "Obvious exits: east")
feed("The room is very dark - you can't see anything")
feed("Runthing pounds small cave worm for 10 damage!")
names = [n for n, _r in (g.view.monsters if g.view else [])]
check(f"dark: what another player hits is in the room ({names})", any("small cave worm" in n for n in names))
# lit: another player's swing doesn't add anything (the room's list says what's here)
feed("Dark Cave", "Obvious exits: east", "The room is dimly lit")
feed("Runthing pounds nasty cave worm for 10 damage!")
names = [n for n, _r in (g.view.monsters if g.view else [])]
check(f"lit: no change from another player's fight ({names})", not any("nasty" in n for n in names))
# mode defaults don't touch Light
st.auto_light = True
st.mode_defaults = {"auto": {"auto_light": False}, "manual": {"auto_light": False}}
b = s.bot
b._mode = "manual"; b.set_mode("auto"); b.set_mode("manual")
check("walking starting/stopping leaves Light on", st.auto_light is True)
# attacked in the dark with a torch in the pack: the torch goes first, before any attack (Tank 12-20: 'bash large cave
# worm' came out as speech three times and the torch stayed unlit)
s2 = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s2._no_log_file = True
sent2 = []
class Tel2(Tel):
    def send_line(self, x): sent2.append(x)
s2.telnet = Tel2(); s2._entered = True
st.auto_light, st.light_cmd, st.auto_combat = True, "", True
f2 = lambda *ls: [s2._line([(l, Style())]) for l in ls]
f2("You are carrying 51 gold crowns, light plate leggings (Legs), torch (Readied/79), maul (Two handed), 4 torch")
s2.state.candidates = [(1, 866)]
f2("The room is very dark - you can't see anything")
f2("The big cave worm lunges at you, but your armour deflects the blow!")
for _ in range(4):
    s2.bot.tick()
first = next((x for x in sent2 if x.startswith(("use ", "bash", "a ", "attack", "aa "))), None)
check(f"dark and attacked: lights the torch before attacking ({sent2})", first == "use torch")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
