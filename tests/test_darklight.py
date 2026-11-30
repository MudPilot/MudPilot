"""'@dark' light coordination (2026-11-29, the old to-do): in a party one light does for the room. A follower in the
dark gives the leader a moment to light it, looks again, and lights its own only if it's still dark; a member who
can't light says '@dark'; the leader lights for a follower (and its walk waits), a member lights for the leader;
nobody lights twice. pMUD's '@darkness' (blinded) isn't '@dark'."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView
from mudpilot.session import Session
from mudpilot import lights as L
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def make(me, leader):
    st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"
    st.my_name, st.party_leader = me, leader
    s = Session(st); s._no_log_file = True
    sent = []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): pass
    s.telnet = Tel(); s._entered = True
    b, g = s.bot, s.state
    b.send = sent.append
    g.in_combat = False
    g.party = {"Miserable": {"hp": 100, "t": time.time()}, "Revolution": {"hp": 100, "t": time.time()}}
    return s, st, b, g, sent


def line(s, t):
    s._line([(t, Style())])


def dark(s):
    """A move into a pitch-black room, as the game answers it (the tracker makes the view '(dark)')."""
    w, g = s.world, s.state
    k, r = next((k, r) for k, r in w.rooms.items() if "N" in r.exits and r.exits["N"].to in w.rooms)
    g.candidates = [k]
    g.note_command("n")
    line(s, "The room is pitch black - you can't see anything")


def lit(g):
    g.view = RoomView("Somewhere", {"N"}); g.view_seq += 1


# --- a follower with a torch: the leader gets first go, then a look, then ours
s, st, b, g, sent = make("Revolution", "Miserable")
st.auto_light_items = True
g.carrying = "2 torches, leather armour (Worn)"
A = b.lights
dark(s)
check(f"dark view read ({g.view and g.view.name})", g.view is not None and g.view.name == "(dark)")
sent.clear()
A.tick()
check(f"follower: no torch straight away — the leader's turn ({sent})", "use torch" not in sent)
A._defer["t"] -= L.PARTY_WAIT + 0.5
A.tick()
check(f"…then a look ({sent})", sent == [""])
dark(s)                                        # still dark after the look
A._defer["t"] -= 3
sent.clear()
A.tick()
check(f"…still dark: lights its own ({sent})", sent == ["use torch"])
check("…and doesn't say @dark (it could light)", "@dark" not in sent)
# the leader lit it in the meantime: no torch of ours
s, st, b, g, sent = make("Revolution", "Miserable")
st.auto_light_items = True
g.carrying = "2 torches"
A = b.lights
dark(s); A.tick(); A._defer["t"] -= L.PARTY_WAIT + 0.5; A.tick()
lit(g)
sent.clear()
for _ in range(3):
    A.tick()
check(f"leader lit it during the wait: no torch of ours ({sent})", "use torch" not in sent)

# --- a follower with nothing to light: '@dark', once, then a look
s, st, b, g, sent = make("Revolution", "Miserable")
A = b.lights
dark(s)
sent.clear()
r = A.tick()
check(f"no light: says @dark ({sent})", r and sent == ["@dark"])
A.tick()
check(f"…once ({sent})", sent.count("@dark") == 1)
A._report["t"] -= L.PARTY_WAIT + 0.5
A.tick()
check(f"…then looks again ({sent})", sent[-1] == "")
dark(s)                                         # nobody lit it: a dark stretch isn't asked about every room
A.tick()
check(f"nobody answered: not again for a while ({sent})", sent.count("@dark") == 1)
st.report_conditions = False
s2, st2, b2, g2, sent2 = make("Revolution", "Miserable"); st2.report_conditions = False
dark(s2); sent2.clear(); b2.lights.tick()
check("'Tell the party…' off: no @dark", "@dark" not in sent2)

# --- the leader with the Light switch: lights for a follower's @dark, the walk waits, no second light
s, st, b, g, sent = make("Miserable", "Miserable")
st.auto_light, st.light_cmd = True, "cast light"
A = b.lights
lit(g)
line(s, 'Revolution says "@dark"')
sent.clear()
r = A.tick()
check(f"leader: lights for Revolution ({sent})", r and sent == ["cast light"])
check(f"…the walk waits ({b.walk_holds()})", "dark" in b.walk_holds())
line(s, 'Revolution says "@dark"')
sent.clear(); A.tick()
check(f"…asked again straight away: not lit twice ({sent})", "cast light" not in sent)
A._hold_at -= 2
A.tick()
check(f"room lit: hold released ({b.walk_holds()})", "dark" not in b.walk_holds())
dark(s)                                         # its own room goes dark too, inside the 20 s
sent.clear(); b.misc_tick()
check(f"the Light switch's own tick doesn't light again ({sent})", sent.count("cast light") == 0)

# --- the leader with a carried light; @darkness / strangers don't count
s, st, b, g, sent = make("Miserable", "Miserable")
st.auto_light_items = True
g.carrying = "2 torches"
A = b.lights
lit(g)
line(s, 'Revolution says "@darkness"')
sent.clear(); A.tick()
check(f"'@darkness' (blinded) isn't '@dark' ({sent})", "use torch" not in sent)
line(s, 'Stranger says "@dark"')
A.tick()
check(f"not a party member: ignored ({sent})", "use torch" not in sent)
line(s, 'Revolution says "@dark"')
A.tick()
check(f"member's @dark: the leader readies a torch ({sent})", "use torch" in sent)

# --- the leader with nothing: says it, no light
s, st, b, g, sent = make("Miserable", "Miserable")
A = b.lights
lit(g)
line(s, 'Revolution says "@dark"')
sent.clear(); A.tick()
check(f"leader without a light: nothing sent ({sent})", sent == [])
# --- a member lights for the leader's @dark
s, st, b, g, sent = make("Revolution", "Miserable")
st.auto_light, st.light_cmd = True, "cast light"
A = b.lights
lit(g)
line(s, 'Miserable says "@dark"')
sent.clear(); A.tick()
check(f"member lights for the leader ({sent})", sent == ["cast light"])
# --- a follower's @dark isn't another follower's job
s, st, b, g, sent = make("Buddy", "Miserable")
g.party["Buddy"] = {"hp": 100, "t": time.time()}
st.auto_light, st.light_cmd = True, "cast light"
lit(g)
line(s, 'Revolution says "@dark"')
sent.clear(); b.lights.tick()
check(f"another follower's @dark: the leader's job ({sent})", sent == [])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
