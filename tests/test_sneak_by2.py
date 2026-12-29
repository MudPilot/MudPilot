"""sneak_by2 hunt, 2026-12-06: Sneak by end to end with a MudPilot follower. A loop starting switches the leader to
Fight (Dan, 12-06) and the follower is told 'sneakby off'. A leader that restarts and isn't sneaking by any more (or
whose loop turned it off before the follower answered its hi) used to leave the follower holding fire for good: the
leader only ever says 'off' for an 'on' it remembers sending."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.partysync import PartySync as _PS
_PS.SNEAKBY_SETTLE_SECS = 0     # (the 1.5 s settle has its own test: test_lag_attack_spam)
from mudpilot.megamud_files import path_from_route
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")


def mk(name, wire):
    cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = name; cfg.auto_combat = True; cfg.party_sync = True
    s = Session(cfg, world_path=DB); s._no_log_file = True
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): wire.append((name, x))
        def close(self): pass
    s.telnet = Tel(); s._entered = True
    s.send = lambda c, *a, **k: wire.append((name, c))
    s.on_alert = lambda m: None
    logs = []
    s.bot.log = lambda m, *a, **k: logs.append(m)
    s.log = lambda m, *a, **k: logs.append(m)
    s.bot._held_now = lambda: False
    g = s.state
    g.max_hp = g.hp = 300; g.char_class = "Mage"
    g.party = {"Miserable": {}, "Revolution": {}}
    return s, cfg, logs


def deliver(wire, sessions):
    """'/Name @mpsync x' sent by one character -> the other's partysync.command."""
    out = list(wire); wire.clear()
    for frm, line in out:
        if line.startswith("/") and " @mpsync " in line:
            to, rest = line[1:].split(" @mpsync ", 1)
            if to in sessions:
                sessions[to].partysync.command(frm, rest)


orc = ("orc", {"name": "orc", "abils": {}, "exp": 100, "hp": 50})
wire = []
L, lc, llogs = mk("Miserable", wire)
F, fc, flogs = mk("Revolution", wire)
L.bot.x._own_party = True
F.bot.x._following = "Miserable"
F.bot.walking = False
F.state.candidates = [(13, 503)]
L.partysync.peers["Revolution"] = {"rest": 0, "hp": 100, "ma": 100, "t": 0}
w = L.world

# the loop (a bit of Tidepool) and a Go to along it
seq = [503, 496, 497, 498, 505]
exits = []
for a, c in zip(seq, seq[1:]):
    exits.append(next(e for e in w.room((13, a)).exits.values() if tuple(e.to) == (13, c)))
loop = path_from_route(w, (13, 503), exits, name="Tidepool bit")
goto = path_from_route(w, (13, 503), exits, name="Go to 13/505")

def at(s, room):
    s.state.candidates = [(13, room)]
    s.state.pending.clear()

# 1. Go to with Sneak by: the follower is told and holds fire
lc.sneak_by = True
L.bot.stop("test"); at(L, 503)
L.bot.start_path(goto, loop=False, checked=True)
L.partysync._tell_sneakby(["Revolution"]); deliver(wire, {"Revolution": F, "Miserable": L})
check("Go to keeps Sneak by", L.bot.combat_mode() == "sneak")
check("follower told: holds fire", F.bot._sneak_by_filter([orc], False) == [])

# 2. the loop starts: leader -> Fight, follower told off, fights
L.bot.stop("test"); at(L, 503)
L.bot.start_path(loop, loop=True, checked=True)
check("loop start: leader on Fight", L.bot.combat_mode() == "fight")
L.partysync._tell_sneakby(["Revolution"]); deliver(wire, {"Revolution": F, "Miserable": L})
check("follower told off: fights", F.bot._sneak_by_filter([orc], False) == [orc])

# 3. leader sneaking again, then restarts: its loop resumes (-> Fight) before the follower answers its hi
lc.sneak_by = True
L.partysync._tell_sneakby(["Revolution"]); deliver(wire, {"Revolution": F, "Miserable": L})
check("sneaking by again: follower holds fire", F.bot._sneak_by_filter([orc], False) == [])
wire2 = []
L2, lc2, _l = mk("Miserable", wire2)
lc2.sneak_by = True                                  # (saved with Sneak by on)
L2.bot.x._own_party = True
L2.bot.stop("test"); at(L2, 503)
L2.bot.start_path(loop, loop=True, checked=True)     # resume.json's loop: Sneak by off before any hi/ok
check("restarted leader: loop -> Fight", L2.bot.combat_mode() == "fight")
F.partysync.command("Miserable", "hi tune lvl=56")   # its hi reaches the follower
L2.partysync.peers["Revolution"] = {"rest": 0, "hp": 100, "ma": 100, "t": 0}   # the follower's ok
L2.partysync._tell_sneakby(["Revolution"]); deliver(wire2, {"Revolution": F, "Miserable": L2})
check("follower of a restarted leader in Fight: fights", F.bot._sneak_by_filter([orc], False) == [orc])
check("...and isn't told it's sneaking by", F.partysync.sneakby_leader() is None)

# 4. a restarted leader that IS still sneaking by: told again, holds fire again
wire3 = []
L3, lc3, _l3 = mk("Miserable", wire3)
lc3.sneak_by = True
L3.bot.x._own_party = True
F.partysync.command("Miserable", "hi tune lvl=56")
L3.partysync.peers["Revolution"] = {"rest": 0, "hp": 100, "ma": 100, "t": 0}
L3.partysync._tell_sneakby(["Revolution"]); deliver(wire3, {"Revolution": F, "Miserable": L3})
check("restarted leader still sneaking by: follower holds fire", F.bot._sneak_by_filter([orc], False) == [])

# 5. someone else's hi doesn't clear it
F.partysync.command("Buddy", "hi tune lvl=10")
check("another MudPilot's hi: still holding fire", F.partysync.sneakby_leader() == "Miserable")

# 6. report 12-29: a follower that can't sneak (Stealth 0) fights with the sneaking leader — the monsters see it anyway
F.bot._sneak_hopeless = lambda: True
check("follower with Stealth 0: fights", F.bot._sneak_by_filter([orc], False) == [orc])
F.bot._sneak_hopeless = lambda: False
check("...one that can sneak still holds fire", F.bot._sneak_by_filter([orc], False) == [])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
