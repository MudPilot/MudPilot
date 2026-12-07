"""2026-12-01 party sim: two real MudPilots (leader Miserable + follower Revolution) on the practice server at once —
invite / @join, following, telepaths, '@party <cmd>', the party breaking at a portal, a follower dropping and coming
back (resume.json 'follow'), @wait / @ok, a toll, a member below a level gate. What it found:
 - a follower left behind telepaths a bare '@wait' (leader_gone_wait_cmd) and never said @ok once it was back with
   the leader: the leader came and got it, then stood with it 45 s ("they look ready but never sent @ok") — party
   11-28 09:41, 11-30 20:51 (extras.leader_watch);
 - a leader standing still a room or two from where it last saw a member (held by that member's @wait) took them
   for 'catching up' for ever and never asked @where (comeback._scattered)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import partysim as ps
from mudpilot.megamud_files import path_from_route

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


def together(ld, fo):
    a, b = ld.p(), fo.p()
    return a is not None and b is not None and tuple(a.room) == tuple(b.room)


def following(ld, fo):
    return fo.p() is not None and ld.p() is not None and fo.p().leader is ld.p()


def loop(w, A, B):
    return path_from_route(w, A, w.route(A, B) + w.route(B, A), name="test loop")


def close(*cs):
    for c in cs:
        try:
            c.s.disconnect()
        except Exception:
            pass
    time.sleep(0.5)


A, B = (1, 1), (1, 20)

# ---- 1. invite / @join, then a loop walked together
BASE = int(os.environ.get("PORT", 2631))   # (runall.py hands each test its own block of ports)
sim = ps.server(BASE + 0, A)
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable")
check("party formed (invite + '/Revolution @join' → join)", ps.form_party(ld, fo))
ld.b.start_path(loop(ld.s.world, A, B), loop=True)
ps.run([ld, fo], 60, lambda: ld.b.laps >= 2)
ld.b.stop("test: look where everyone is")
ps.run([ld, fo], 3)
check(f"two laps walked ({ld.b.laps})", ld.b.laps >= 2)
check(f"still following, same room ({ld.p().room} / {fo.p().room})", following(ld, fo) and together(ld, fo))
check(f"the follower's tracker knows where it is ({fo.s.state.room} / {fo.p().room})",
      tuple(fo.s.state.room or ()) == tuple(fo.p().room))

# ---- 2. knocked off the loop (flung to 1/143, still in the party): the leader goes and gets them, no 45 s stand
ld.b.rego()
ps.run([ld, fo], 4)
p = fo.p(); p.room = (1, 143)
p.push([sim.render(p)])
t1 = time.time()
ps.run([ld, fo], 120, lambda: together(ld, fo) and ld.b.walking and time.time() - t1 > 5
       and not ld.s.remote.holding())
check(f"knocked off: back together and walking in {time.time() - t1:.0f} s", together(ld, fo) and ld.b.walking
      and time.time() - t1 < 75)
behind = fo.said("haven't been in this room")
# (hunt 12-06 exceptions: the leader can reach us and walk on a tick before our next room view shows it - the @ok
#  follows a moment later; checking at that very instant failed ~1 run in 2 under the parallel suite)
ps.run([ld, fo], 8, lambda: not behind or fo.said("Told Miserable @ok"))
check(f"the follower's left-behind @wait got its @ok ({behind[:1]} {fo.said('Told Miserable @ok')[:1]})",
      not behind or fo.said("Told Miserable @ok"))
check(f"no 'never sent @ok' stand ({ld.said('never sent @ok')[:1]})", not ld.said("never sent @ok"))
close(ld, fo)

# ---- 3. a portal that breaks the party ('ask Lord teleport', 1/160 → 1/224): through, invited back, following
sim = ps.server(BASE + 1, (1, 160))
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable")
ps.form_party(ld, fo)
ld.b.goto((1, 224))
t1 = time.time()
ps.run([ld, fo], 40, lambda: tuple(ld.p().room) == (1, 224) and together(ld, fo) and following(ld, fo))
check(f"portal: through together and following again in {time.time() - t1:.0f} s",
      together(ld, fo) and following(ld, fo) and time.time() - t1 < 20)
check(f"…brought with '@party' ({ld.said('Bringing the party')[:1]})", ld.said("Bringing the party through"))
close(ld, fo)

# ---- 4. @wait / @ok: the follower rests, the leader holds, then carries on
sim = ps.server(BASE + 2, A)
ld = ps.Char(sim, "Miserable", "Revolution", auto_rest=True)
fo = ps.Char(sim, "Revolution", "Miserable", auto_rest=True, hangup_low_hp=False)
ps.form_party(ld, fo)
ld.b.start_path(loop(ld.s.world, A, B), loop=True)
ps.run([ld, fo], 4)
fo.p().hp = 50
fo.s.send("")
t1 = time.time()
ps.run([ld, fo], 90, lambda: fo.said("Told Miserable @ok"))
ps.run([ld, fo], 3)
check(f"follower: @wait then @ok ({fo.said('Told Miserable')[:2]})", fo.said("to wait") and fo.said("@ok"))
check(f"leader held, then released ({ld.said('Holding for|released')[:2]})",
      ld.said("Holding for Revolution") and ld.said("sent @ok — released"))
check(f"walking again together ({ld.b.walking}, {together(ld, fo)})", ld.b.walking and together(ld, fo))
close(ld, fo)

# ---- 5. a toll on the way (gates on): each pays, they arrive together
sim = ps.server(BASE + 3, (1, 1380), gates={"level": 55, "cash": 5000})
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable")
ps.form_party(ld, fo)
ld.b.goto((1, 1390))
ps.run([ld, fo], 60, lambda: tuple(ld.p().room) == (1, 1390) and together(ld, fo) and not ld.b.walking)
check(f"toll: arrived together ({ld.p().room}, {fo.p().room})", tuple(ld.p().room) == (1, 1390) and together(ld, fo))
check(f"…both paid ({ld.p().cash}, {fo.p().cash})", ld.p().cash == 4995 and fo.p().cash == 4995)
close(ld, fo)

# ---- 6. a member below a level gate: the leader won't take the party through it
sim = ps.server(BASE + 4, (1, 72), gates={"level": 55}, opts={"Revolution": {"level": 5}})
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable", level=5)
ps.form_party(ld, fo)
ps.run([ld, fo], 4, lambda: ld.b.route_level() == 5)
check(f"party sync: routes on the lowest level ({ld.b.route_level()})", ld.b.route_level() == 5)
ld.b.goto((1, 168))
t1 = time.time()
ps.run([ld, fo], 30, lambda: ld.said("aren't big enough") or (ld.b.walking and time.time() - t1 > 3))
check(f"level gate: not walked into ({ld.said('big enough')[:1]})", ld.said("aren't big enough") and together(ld, fo))
close(ld, fo)

# ---- 7. the follower restarts (control folder): @stop, resume.json 'follow', back in, invited, @rego
import json, tempfile
from mudpilot import control
sim = ps.server(BASE + 5, A)
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable")
ps.form_party(ld, fo)
ld.b.start_path(loop(ld.s.world, A, B), loop=True)
ps.run([ld, fo], 3)
d = tempfile.mkdtemp()
c = control.ControlBox(fo.s, folder=d)
fo.s.send("/Miserable @stop")
c.write_resume()
ps.run([ld, fo], 2)
check("resume.json says whom we follow", json.load(open(os.path.join(d, "resume.json"))).get("follow") == "Miserable")
fo.s.telnet.close()
ps.run([ld], 5)
fo.open()
control.ControlBox(fo.s, folder=d).load_resume()
t1 = time.time()
ps.run([ld, fo], 90, lambda: following(ld, fo) and ld.b.walking)
check(f"restart: following again and walking in {time.time() - t1:.0f} s", following(ld, fo) and ld.b.walking
      and time.time() - t1 < 40)
l0 = ld.b.laps
ps.run([ld, fo], 30, lambda: ld.b.laps > l0)
ld.b.stop("test: look where everyone is")
ps.run([ld, fo], 3)
check(f"…the loop goes on together ({ld.b.laps - l0} lap; {ld.p().room} / {fo.p().room}, following {following(ld, fo)})",
      ld.b.laps > l0 and together(ld, fo) and following(ld, fo))
close(ld, fo)

# ---- 8. a Go to over the sea (portals, then the Terra Fuego boat): the party sails, lands, regroups — and nobody
#         is told to buy the passage again on the far pier
sim = ps.server(BASE + 6, A, gates={"level": 55, "strength": 250, "bash_rate": 1.0, "search_rate": 1.0, "cash": 5000000})
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable")
ps.form_party(ld, fo)
ld.b.goto((13, 503))
t1 = time.time()
ps.run([ld, fo], 240, lambda: tuple(ld.p().room) == (13, 503) and together(ld, fo) and following(ld, fo)
       and not ld.b.walking)
check(f"boat: at Tidepool together, following ({ld.p().room}, {fo.p().room}) in {time.time() - t1:.0f} s",
      tuple(ld.p().room) == (13, 503) and together(ld, fo) and following(ld, fo))
again = [c for t, who, c in sim.cmdlog if who == "Revolution" and c.startswith("secure passage")]
check(f"…the passage bought once ({again})", len(again) <= 1)
close(ld, fo)

# ---- 9. an invite straight after a join, the party broken in between: joined again, not taken for the same invite
sim = ps.server(BASE + 7, A)
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable")
ps.form_party(ld, fo)
sim.drop_follower(fo.p())                            # the party breaks (a portal, 'climb out'…)
ps.run([ld, fo], 2)
ld.s.send("invite Revolution")
ps.run([ld, fo], 6, lambda: following(ld, fo))
check(f"re-invited within 15 s of the last join: joined again ({fo.p().leader and fo.p().leader.name})",
      following(ld, fo))
close(ld, fo)

print("ALL PASS" if ok else "SOME FAILED", flush=True)
os._exit(0 if ok else 1)
