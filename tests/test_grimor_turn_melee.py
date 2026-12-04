"""Grimor (Cleric 7, Paradigm, 2026-12-03), two reports:
1. "starting fight with combat before switching to turn for no apparent reason" — MA 16 with a 15 reserve: melee; a
   regen tick to 20 → 'turn' mid-fight (*Combat Off* / *Engaged*, a lost round); MA 16 again → 'aa'.
2. "switching back to turn then combat again between rounds … after max casts hit" — Paradigm's "You cast turn undead
   ON fierce zombie for 19 damage!" never counted as landing (only 'at' / "Your …" did), so ~10 s after the cast it
   was re-sent and counted; a mid-fight 'bles' / 'prev' *Combat Off* started the Max casts count over → 'turn' again.
Max casts now counts the rounds the game casts it (turn undead casts twice a round: one count a round)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
T = [time.time()]
time.time = lambda: T[0]
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
st.char_class = "Cleric"; st.auto_combat = True; st.auto_spells = True; st.attack_cmd = "aa {target}"
st.spell_mana_reserve = 15; st.overkill_mode = "melee"; st.overkill_pct = 30; st.stall_secs = 8.0
st.monster_spells = {"skeleton": {"spell": "turn", "variants": True}, "zombie": {"spell": "turn", "variants": False}}
st.char_level = 7; g.level = 7; g.max_hp = g.hp = 91
g.known_spells = st.known_spells = ["harm", "mihe", "bles", "turn", "prev"]
st.buffs = []


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


def tick(secs, step=0.25):
    end = T[0] + secs
    while T[0] < end:
        T[0] += step
        b.tick()


def room(ma, *mobs):
    feed(f"[HP=91/MA={ma}]:", "Graveyard", f"Also here: {', '.join(mobs)}.", "Obvious exits: north, south, east, west",
         f"[HP=91/MA={ma}]:")


def cast_round(ma, mob):
    feed(f"[HP=91/MA={ma}]:You attempt to cast turn undead, but fail.",
         f"[HP=91/MA={ma}]:You cast turn undead on {mob} for 19 damage!",
         f"[HP=91/MA={ma}]:The {mob} swipes at you with its claws!")


def attacks():
    return [x for x in sent if x.split()[:1] and x.split()[0] in ("turn", "aa")]


def new_fight(maxc, ma, *mobs):
    global sent
    sent.clear(); T[0] += 60
    g.in_combat = False; b._melee_on = False; b._last_spell = None; b._cast_target = None; b._cool.clear()
    b.x._casts_this_fight = 0; b.x._cast_unresolved = 0.0; b._kill_at = 0
    st.max_off_casts = maxc
    g.max_ma = 34; g.ma = ma
    g.pending.clear()                      # (the look after the last kill: answered by this room)
    room(ma, *mobs)


# --- 'on' counts as landing: no Max casts → one 'turn' for the whole fight, never re-sent
new_fight(0, 30, "skeleton")
tick(0.5); feed("*Combat Engaged*")
for _ in range(4):
    tick(1.0); cast_round(30, "skeleton"); tick(4.0)
check(f"'You cast … on' = landing: turn sent once in 20 s ({attacks()})", attacks() == ["turn skeleton"])

# --- Max casts 2 = two cast rounds, then melee once (turn casts twice a round: one count a round)
new_fight(2, 30, "fierce zombie", "skeleton")
tick(0.5); feed("*Combat Engaged*")
tick(1.0); cast_round(30, "fierce zombie")
tick(4.0)
check(f"round 1: still on turn ({attacks()})", attacks() == ["turn fierce zombie"])
cast_round(30, "fierce zombie")
tick(1.0)
check(f"round 2 = max casts: melee ({attacks()})", attacks() == ["turn fierce zombie", "aa fierce zombie"])
feed("*Combat Off*", "[HP=91/MA=30]:*Combat Engaged*")
tick(3.0)
# a mid-fight bless: its *Combat Off* isn't the fight ending
b.send("bles"); feed("*Combat Off*", "[HP=91/MA=28]:You attempt to cast bless, but fail.")
tick(0.5); feed("*Combat Engaged*")
for _ in range(2):
    feed("[HP=91/MA=30]:You whap fierce zombie for 23 damage!", "The skeleton swipes at you with its claws!")
    room(30, "fierce zombie", "skeleton")
    tick(5.0)
check(f"after max casts + a mid-fight bless: no 'turn' again ({attacks()})",
      not any(x.startswith("turn") for x in attacks()[2:]))
check(f"…count kept ({b.x._casts_this_fight})", b.x._casts_this_fight >= 2)
# the zombie dies: the fight with the skeleton starts the count over
feed("[HP=91/MA=30]:The zombie collapses without a sound.", "[HP=91/MA=30]:You gain 70 experience.",
     "[HP=91/MA=30]:*Combat Off*")
check("a kill starts the count over", b.x._casts_this_fight == 0)

# --- report 1: melee at the reserve; a regen tick mid-fight doesn't flip it to turn and back
new_fight(2, 16, "big skeleton")
tick(4.0)
check(f"MA 16, reserve 15, turn 2: opens on melee ({attacks()})", attacks() == ["aa big skeleton"])
feed("*Combat Engaged*", "[HP=91/MA=16]:The big skeleton swipes at you with its claws!")
feed("[HP=91/MA=20]:")
tick(3.0)
check(f"regen tick to 20 mid-fight: stays on melee ({attacks()})", attacks() == ["aa big skeleton"])
feed("[HP=91/MA=26]:")
tick(3.0)
check(f"mana for two rounds over the reserve: switches to turn ({attacks()})",
      attacks() == ["aa big skeleton", "turn big skeleton"])
# the next fight at MA 20 opens on turn again
new_fight(2, 20, "skeleton")
tick(1.5)
check(f"next fight, MA 20: opens on turn ({attacks()})", attacks() == ["turn skeleton"])

# --- a count left over from a fight whose end we missed doesn't open the next one on melee
new_fight(2, 30, "skeleton")
b.x._casts_this_fight = 2
tick(1.5)
check(f"stale count out of combat: opens on turn ({attacks()})", attacks() == ["turn skeleton"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
