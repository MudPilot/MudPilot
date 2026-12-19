"""(12-13, a party-sim bug hunt) A sorceress casting in the dark ("Nanati sorceress fires … at Tommy", no "The") is
put on the room's list and fought; *Combat Off* doesn't wipe a dark room's list. Probe: the real lines from the 12-13 White Corridor trace (Stock board, data-omniv1 / data-Mystic traces,
14:03) fed through a real Session (raw bytes through the telnet queue, so the realm's '\\x08' backspace junk and prompt
prefixes are parsed the way they are live). Fake clock. Checks what the room's monster list holds in the dark."""
import os, sys, time, queue
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass
T = [time.time()]
time.time = lambda: T[0]
from mudpilot import config
from mudpilot.session import Session

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


def mk(name="Miserable"):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.board = "Stock"
    st.auto_combat = True; st.auto_spells = False; st.auto_rest = False
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
    sent = []

    class Tel:
        connected = True
        events = queue.Queue()
        def send_line(self, x): sent.append(x)
        def send_raw(self, x): pass
        def close(self): pass
    s.telnet = Tel(); s._entered = True
    s.bot.log = lambda m, *a, **k: None
    g = s.state
    g.max_hp = g.hp = 250; g.level = 50; st.char_level = 50
    g.party = {"Miserable": {}, "Dimebag": {}, "Tommy": {}}
    return s, st, sent


def rx(s, txt, secs=0.3):
    s.telnet.events.put(("data", txt))
    end = T[0] + secs
    while T[0] < end:
        T[0] += 0.05
        s.poll()


def names(s):
    v = s.state.view
    return [sh for sh, _r in (v.monsters if v else [])]


P = "[HP=218/MA=31]:"
s, st, sent = mk()
g = s.state
g.candidates = [(15, 254)]
g.note_command("")
rx(s, "\r\nWhite Corridor\r\nObvious exits: north, south, east, west\r\n" + P)
# --- the leader steps n into the bubble; the sorceresses follow it in (14:03:14)
g.note_command("n")
rx(s, "\r\nThe room is pitch black - you can't see anything\r\n" + P +
   "Dimebag walks into the room from the sP\x08outh.\r\n" + P + "Tommy walks into the room from the sP\x08outh.\r\n" + P +
   "nanati sorceress moves into the room from the sP\x08outh.\r\n" + P +
   "big nanati sorceress moves into the room from the sP\x08outh.\r\n" + P)
check(f"dark room tracked one step on (15/252): {g.room}", g.room == (15, 252))
check(f"both walk-ins on the list: {names(s)}", sorted(names(s)) == ["big nanati sorceress", "nanati sorceress"])
# --- the fight: our re-attack prints '*Combat Off*' then '*Combat Engaged*' (the realm does that on every re-attack)
rx(s, "bash big nanati sorceress\r\n*Combat Off*\r\n" + P + "*Combat Engaged*\r\n" + P)
check(f"after a re-attack's *Combat Off* the unseen sorceress is still known: {names(s)}",
      "nanati sorceress" in names(s))
# --- small sorceress attacks: claw (The …) and spells (no 'The')
s2, st2, sent2 = mk()
s2.state.candidates = [(15, 252)]
rx(s2, "\r\nThe room is pitch black - you can't see anything\r\n" + P)
rx(s2, "Nanati sorceress fires an eldritch bolt at you for 58 damage!\r\n" + P)
check(f"'Nanati sorceress fires an eldritch bolt at you' puts it on the list: {names(s2)}",
      "nanati sorceress" in [n.lower() for n in names(s2)])
s3, st3, sent3 = mk()
s3.state.candidates = [(15, 252)]
rx(s3, "\r\nThe room is pitch black - you can't see anything\r\n" + P)
rx(s3, "Big nanati sorceress fires an eldritch bolt at Tommy for 64 damage!\r\n" + P)
check(f"'Big nanati sorceress fires … at Tommy' (a member) puts it on the list: {names(s3)}",
      any("nanati sorceress" in n.lower() for n in names(s3)))
# --- big one on the list; the small one claws Tommy: a second monster, not the big one again
s4, st4, sent4 = mk()
s4.state.candidates = [(15, 252)]
rx(s4, "\r\nThe room is pitch black - you can't see anything\r\n" + P)
rx(s4, "The big nanati sorceress swipes at you with its claws!\r\n" + P)
rx(s4, "The nanati sorceress claws Tommy for 7 damage!\r\n" + P)
check(f"'The nanati sorceress claws Tommy' with 'big nanati sorceress' listed: both on the list: {names(s4)}",
      len(names(s4)) == 2)
# --- no false positives / the list still heals itself
s5, st5, sent5 = mk()
s5.state.candidates = [(15, 252)]
rx(s5, "\r\nThe room is pitch black - you can't see anything\r\n" + P)
rx(s5, "Dimebag casts minor healing on Tommy!\r\n" + P + "Lexia casts fireball at you for 30 damage!\r\n" + P)
check(f"a member's heal / a player's spell put nothing on the list: {names(s5)}", names(s5) == [])
# (0.8.280, Dan: "attack a monster in a dark room if it sees the party engage" — a member's hit now adds it)
rx(s5, "Tommy punches nanati sorceress for 12 damage!\r\n" + P)
check(f"a member hitting it in the dark puts it on the list: {names(s5)}", names(s5) == ["nanati sorceress"])
rx(s5, "The big nanati sorceress swipes at you with its claws!\r\n" + P)
rx(s5, "You don't see big nanati sorceress here!\r\n" + P)
check(f"'You don't see X here' still takes it off in the dark: {names(s5)}", names(s5) == ["nanati sorceress"])
s6, st6, sent6 = mk()
s6.state.candidates = [(15, 252)]
s6.state.note_command("")
rx(s6, "\r\nWhite Corridor\r\nAlso here: nanati shadow.\r\nObvious exits: north, south, east, west\r\n" + P)
rx(s6, "*Combat Off*\r\n" + P)
check(f"lit room: *Combat Off* still clears the list for the look: {names(s6)}", names(s6) == [])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
