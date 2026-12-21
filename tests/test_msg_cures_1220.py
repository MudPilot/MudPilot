"""Hunt 12-20 messages_cures.

1. Our own 'P' in 'par' is our poison (Stock 12-19 12:46: the blow-dart trap poisoned Dimebag — "Blow darts shoot out
   from the walls, piercing you!" never says 'poisoned' — it cured Hog and Tommy and stayed poisoned ~3 min itself).
2. A cure we cast on someone else ("You cast cure poison on Hog!") doesn't clear OUR poison.
3. Violet fluid blinds you; the look after it ("You are blind.") is the shipped 'blind' rule, whose end line replaced
   violet fluid's: "The violet fluid covering you dries up." no longer cleared blind (2 more minutes, Stock 12-19 ×3).
4. A shipped guessed hold firing on top of a real one doesn't turn the real one back into a guess."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp()
from mudpilot.session import Session
from mudpilot.ansi import Style

ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name)


st = config.Settings(); st.save = lambda: None
st.my_name = "Dimebag"
st.cure_poison_cmd = "cure"
st.ignore_poison = False
st.party_cures = True
st.message_rules_on = True
s = Session(st); s._no_log_file = True
sent = []


class Tel:
    connected = True
    events = __import__("queue").Queue()

    def send_line(self, x): sent.append(x)

    def close(self): self.connected = False


s.telnet = Tel(); s._entered = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
b, x, gs = s.bot, s.bot.x, s.state


def par(me_flag="P", tommy_flag=""):
    feed("par",
         "You are following Miserable.",
         "The following people are in your travel party:",
         "  Miserable Cunt                 (Ranger)     [M:100%] [H: 92%]   - Frontrank",
         f"  Tommy Chong                    (Mystic)     [K: 14%] [H: 93%]{tommy_flag}  - Midrank",
         f"  Dimebag Darrel                 (Priest)     [M: 92%] [H:100%]{me_flag}  - Backrank",
         "[HP=220/MA=152]:")


# --- 1. own P in par
x.ailments.clear()
par("P")
x.care._sync()
check("own 'P' in par → poisoned", "poison" in x.ailments)
sent.clear()
b.slot_free = lambda: True
b._cool.clear() if hasattr(b, "_cool") else None
x.cure_tick()
check(f"… and we cure ourselves ({sent})", "cure" in sent)
feed("You cast cure poison on Dimebag!")
check("our own cure line clears it", "poison" not in x.ailments)
par("")
x.care._sync()
check("clean par: not poisoned", "poison" not in x.ailments)
st.cure_poison_cmd = ""
par("P")
x.care._sync()
check("no cure set: own 'P' doesn't set poison (rest logic unchanged)", "poison" not in x.ailments)
st.cure_poison_cmd = "cure"
par("")
x.care._sync()
# 3 casts that don't take → a minute before par starts it again
x.ailments.clear()
par("P")
x.care._sync()
t0 = x.ailments.get("poison")
x._cure_gave_up = {"poison": time.time()}
x.ailments.pop("poison", None)
par("P")
x.care._sync()
check("gave up after 3 casts: 'par' doesn't start it again at once", "poison" not in x.ailments)

# --- 1b. a member's poison the cure doesn't take: 3 casts, then a minute's pause (was: every 6 s for good)
x.ailments.clear(); x._cure_gave_up = {"poison": time.time()}
care = x.care
care.cond.clear(); care._tries.clear(); care._tried.clear()
from mudpilot.gamestate import RoomView
gs.view = RoomView("Darkened Tunnels", {"N"}, players=["Tommy", "Miserable"])
casts = 0
for i in range(8):
    par("P", "P")
    care._sync()
    care._tried = {k: v - 7 for k, v in care._tried.items()}     # 7 s on: past the 6 s gap
    sent.clear()
    care.tick()
    casts += sum(1 for c in sent if c == "cure Tommy")
check(f"P that stays: 3 casts, not one every par ({casts})", casts == 3)
care._tried = {k: v - 61 for k, v in care._tried.items()}
par("P", "P"); care._sync(); sent.clear(); care.tick()
check(f"… a minute on it tries again ({sent})", "cure Tommy" in sent)
par("", ""); care._sync()
check("a clean par ends the bout", ("Tommy", "poison") not in care._tries)
par("", "")
care._sync()

# --- 2. a cure on someone else isn't ours
x.ailments.clear()
x._cure_gave_up = {}
x.ailments["poison"] = time.time()
feed("You cast cure poison on Hog!")
check("'You cast cure poison on Hog!' leaves our poison", "poison" in x.ailments)
feed("Evolution casts cure poison on Tommy!")
check("'Evolution casts cure poison on Tommy!' leaves our poison", "poison" in x.ailments)
feed("Miserable casts cure poison on you!")
check("'… casts cure poison on you!' clears it", "poison" not in x.ailments)

# --- 3. violet fluid blind
m = s.msgrules
m.conditions.clear(); x.ailments.clear(); m._fired.clear()
feed("You are covered in a burning violet fluid!")
check("violet fluid → blind", "blind" in m.conditions)
feed("You are blind.")
check("the look's 'You are blind.' keeps it blind", "blind" in m.conditions)
feed("The violet fluid covering you dries up.")
check(f"violet fluid drying up clears blind ({list(m.conditions)})", "blind" not in m.conditions
      and "blind" not in x.ailments)
m.conditions.clear(); x.ailments.clear(); m._fired.clear()
feed("You are blind.")
feed("You can see again!")
check("plain blind still clears on 'You can see again!'", "blind" not in m.conditions)

# --- 4. a guessed hold on top of a real one
m.conditions.clear(); x.ailments.clear(); m._fired.clear()
feed("You are bound by sticky threads!")
check("sticky threads → real hold", m.holding_walk())
feed("You are too scared to flee!")              # giant skeleton shriek: a shipped 'can't move' guess
check(f"a guessed hold after it doesn't let the walk go ({m.holding_walk()})", m.holding_walk())
feed("The organic cords binding you dissolve!")
check("the threads' end line still frees us", not m.holding_walk() and "held" not in m.conditions)

# --- 5. a missed "You get back on your feet" doesn't gag our @held / @ok for good
m.conditions.clear(); x.ailments.clear(); x.care._reported.clear()
sent.clear()
feed("You are knocked to the ground!")
check(f"knocked → @held ({sent})", any("@held" in c for c in sent))
x.ailments["knocked"] -= 61                       # the 'back on your feet' line never came
sent.clear()
x.care.tick()
check(f"a minute flat with no line: knocked let go, @ok said ({sent})",
      "knocked" not in x.ailments and any("@ok" in c for c in sent))
sent.clear()
feed("You are knocked to the ground!")
check(f"the next knock-down says @held again ({sent})", any("@held" in c for c in sent))

# --- 6. bless wear-off guesses: chat and monster death lines aren't learned
from mudpilot import spells as SP
SP.spell_duration = lambda sp, lvl=None: 240
b.spell_for_cast = lambda k: {"Name": "way of the tiger"}
b.learned_duration = lambda bb: 0


def fresh_buff():
    st.buffs = [{"cast": "tige", "name": "tige", "on_msg": "", "off_msg": ""}]
    b._buff_cast["tige"] = time.time() - 200
    b._buff_off.pop("tige", None)
    x._off_guess = None
    return st.buffs[0]


bf = fresh_buff()
gs.view = RoomView("Cave", {"N"}, players=[])
feed("Hog gossips: my lag fades away now")
check(f"chat isn't a wear-off ({bf.get('off_msg')!r})", not bf.get("off_msg"))
bf = fresh_buff()
gs.view = RoomView("Cave", {"N"}, monsters=[("angry spirit", None)], players=[])
feed("The spirit gasps loudly, sighs, and disappears.")
check(f"a monster in the room 'disappears' isn't a wear-off ({bf.get('off_msg')!r})", not bf.get("off_msg"))
bf = fresh_buff()
gs.view = RoomView("Cave", {"N"}, players=[])
feed("The spirit gasps loudly, sighs, and disappears.", "You gain 162 experience.")
check(f"… nor one followed by the kill's experience ({bf.get('off_msg')!r})", not bf.get("off_msg"))
bf = fresh_buff()
feed("Your fur fades away.")
check(f"a real wear-off is still learned ({bf.get('off_msg')!r})", bf.get("off_msg") == "Your fur fades away.")

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
