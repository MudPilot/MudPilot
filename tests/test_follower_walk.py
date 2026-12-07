"""Follower room tracking, hunt 2026-12-06 (follower_walk): a peek the game refuses must leave the queue.
Revolution's trace 12-05: 'Heard something west — looking' right after a follow step peeks from the new room, and the
realm answers "There are no exits to the west!" (or "…downwards!", or "The door is closed in that direction!" at a
door). None of those took the peek off `state.pending`, so it sat there for good (one from 09:39 to 20:34): later rooms
were matched against it, 'refresh' / quest-flag 'abil' / 'pro' all wait for an empty queue (Revolution's 10-min quest
watch at 20:34 read 'abil' 0 times), and at 22:28:54 the fear run's room was taken as that peek's answer — '@where'
told Miserable 3/724, 'pro' said 3/725. Replay of the 12-05/06 trace: queue non-empty 99% of the time → 2%."""
import os, sys, time
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(here))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.worlddb import DIR_WORDS
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
w, gs = s.world, s.state
feed = lambda *ls: [gs.feed_line([(l, Style())]) for l in ls]


def normal(r):
    return {d: e for d, e in r.exits.items() if e.kind == "normal" and e.to in w.rooms}


def unique(k):
    r = w.room(k)
    return r and w.is_room_name(r.name) and len(w.by_name.get(r.name.lower(), [])) == 1


chain = None
for a, ra in w.rooms.items():
    if not unique(a):
        continue
    for d1, e1 in normal(ra).items():
        if e1.to != a and unique(e1.to):
            chain = (a, d1, e1.to)
            break
    if chain:
        break
a, d1, b = chain


def show(k):
    r = w.room(k)
    feed(r.name, "Obvious exits: " + (", ".join(DIR_WORDS[x] for x in normal(r)) or "none"))


nodir = next(d for d in DIR_WORDS if d not in w.room(a).exits and d not in ("U", "D"))

# 1. 'l w' where there's no way west: Paradigm's answer takes the peek off the queue
gs.candidates = [a]; gs.pending.clear()
gs.note_command(f"l {DIR_WORDS[nodir]}")
fails = gs.move_failed
feed(f"There are no exits to the {DIR_WORDS[nodir]}!")
check(f"'There are no exits to the {DIR_WORDS[nodir]}!' answers the peek ({list(gs.pending)})", not gs.pending)
check("…not a failed move, still here", gs.move_failed == fails and gs.room == a)

# 2. … with the prompt in front, and up / down ("There are no exits downwards!")
for word, cmd in (("downwards", "l d"), ("upwards", "l u")):
    gs.candidates = [a]; gs.pending.clear()
    gs.note_command(cmd)
    feed(f"[HP=866/MA=427]:There are no exits {word}!")
    check(f"'There are no exits {word}!' answers '{cmd}' ({list(gs.pending)})", not gs.pending)

# 3. a peek at a closed door (12-05 09:39, the fallen angel's room): answered, not a failed move
gs.candidates = [a]; gs.pending.clear()
gs.note_command("l s")
fails = gs.move_failed
feed("The door is closed in that direction!")
check(f"'The door is closed in that direction!' answers the peek ({list(gs.pending)})", not gs.pending)
check("…and isn't counted as a failed move", gs.move_failed == fails)

# 4. a move typed before the peek: the door line is the move's (oldest first), the peek still waits for its room
gs.candidates = [a]; gs.pending.clear()
gs.note_command("n"); gs.note_command("l s")
fails = gs.move_failed
feed("The door is closed in that direction!")
check("move then peek: the door line fails the move, the peek is still waiting",
      gs.move_failed == fails + 1 and [e[0] for e in gs.pending] == ["peek"])
gs.pending.clear()

# 5. the 12-05 22:28 case: a refused peek, then something moves us with nothing asked (a fear run): we're placed there
gs.candidates = [a]; gs.pending.clear()
gs.note_command(f"l {DIR_WORDS[nodir]}")
feed(f"There are no exits to the {DIR_WORDS[nodir]}!")
show(b)
check(f"after the refused peek, a room nobody asked for moves the tracker ({gs.room} vs {b})", gs.room == b)

# 6. '@party ask deckhand return' (party trace 12-05 23:31): the party breaks on the way; the 'par' list from before
#    the trip still names the leader — that's not "back in their party" (the @invite asks stopped there)
from mudpilot.gamestate import RoomView
sent = []
s.send = lambda c, **k: sent.append(c)
logs = []
s.log = lambda m, *a, **k: logs.append(m)
now = time.time()
s._connected_at = now - 60
s.bot.x._following = None
gs.candidates = [a]
gs.view = RoomView(w.room(a).name, set(normal(w.room(a))), players=["Miserable"], t=now)
gs.party = {"Miserable": {"class": "Mage", "ma": 100, "hp": 100, "rank": "", "t": now - 3, "flags": ""}}
s._rejoin = {"leader": "Miserable", "t": now - 1, "asked": now - 1, "tries": 1, "joined": False,
             "ask_first": True, "no_rego": True}
s._rejoin_tick()
check(f"a party list from before the trip isn't 'back in' ({logs})",
      s._rejoin is not None and not any("Back in" in m for m in logs))
gs.party["Miserable"]["t"] = time.time() + 0.01            # a fresh 'par' answer lists them
s._rejoin_tick()
check(f"a fresh party list is ({logs})", s._rejoin is None and any("Back in Miserable's party" in m for m in logs))

# 7. two real MudPilots on the practice server: the follower peeks a way that isn't there, then follows a loop
import partysim as ps
from mudpilot.megamud_files import path_from_route
BASE = int(os.environ.get("PORT", 47700))
A, B = (1, 1), (1, 20)
sim = ps.server(BASE + 0, A)
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable")
try:
    check("party formed", ps.form_party(ld, fo))
    nd = next(d for d in DIR_WORDS if d not in ps.world().room(A).exits and d not in ("U", "D"))
    # (the practice server's lines carry no ESC[K, so a line straight after a telepath is read as the chat's wrapped
    #  second half: let the party chatter settle and end on a 'par' answer first)
    ps.run([ld, fo], 3)
    fo.s.send("par", from_bot=True)
    ps.run([ld, fo], 1)
    fo.s.send(f"l {DIR_WORDS[nd]}", from_bot=True)
    ps.run([ld, fo], 2)
    check(f"the follower's refused peek is answered ({list(fo.s.state.pending)})", not fo.s.state.pending)
    sw = ld.s.world
    lp = path_from_route(sw, A, sw.route(A, B) + sw.route(B, A), name="test loop")
    ld.b.start_path(lp, loop=True)
    ps.run([ld, fo], 45, lambda: ld.b.laps >= 1)
    ld.b.stop("test: look where everyone is")
    ps.run([ld, fo], 3)
    check(f"a lap walked together ({ld.b.laps})", ld.b.laps >= 1 and fo.p() is not None and
          tuple(fo.p().room) == tuple(ld.p().room))
    check(f"the follower's tracker knows where it is ({fo.s.state.room} / {fo.p().room})",
          tuple(fo.s.state.room or ()) == tuple(fo.p().room))
    check(f"…and nothing is left waiting in its queue ({list(fo.s.state.pending)})", not fo.s.state.pending)
finally:
    for c in (ld, fo):
        try:
            c.s.disconnect()
        except Exception:
            pass
    time.sleep(0.3)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
