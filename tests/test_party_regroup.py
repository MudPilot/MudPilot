"""2026-12-06 party regroup hunt: two real MudPilots (leader Miserable + follower Revolution) on the practice server, the
party broken the ways the game breaks it — fear (the follower runs off confused, '@wait (confused)', then it wears
off), a sinkhole / vortex that flings the follower away and breaks the party, the follower's line dropping (auto
reconnect), the leader's line dropping. After each: back together, following, walking — and no @wait left standing
on either side. What it found (both seen live, party 12-05):
 - a member whose line dropped while the leader was out looking for them (the game says "X is no longer following
   you." first, then "X just disconnected!!!" — the party's already gone, so the leader wasn't 'leading'): it searched
   the trail for someone who was logged off, ignored "X just entered the Realm" and walked off (20:45, Black
   Wasteland → Negative Power Plane, then a 155-step Go to) — comeback.feed_line;
 - a fear ran the follower into a look-alike room and its @where answer was the room it had 'pro'd before (or the
   first of several it wasn't sure of): the leader went to the wrong room, waited 20 s, asked again (22:29, 3/719 vs
   3/712) — remote.c_where.
Also: the practice server said "X just disconnected!!!." (MajorMUD has no full stop there) — simserver."""
import os, socket, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import partysim as ps
from mudpilot.megamud_files import path_from_route

ok = True
ONLY = set(os.environ.get("ONLY", "").split(",")) - {""}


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
    if os.environ.get("DUMP"):
        rows = sorted((t, c.name[:3], m) for c in cs for t, m in c.logs)
        with open(os.path.join(os.environ["DUMP"], f"dump_{cs[0].st.port}.txt"), "w", encoding="utf-8") as f:
            for t, n, m in rows:
                f.write(f"{time.strftime('%H:%M:%S', time.localtime(t))}.{int(t * 10) % 10} {n} {m}" + "\n")
    for c in cs:
        try:
            c.s.disconnect()
        except Exception:
            pass
    time.sleep(0.5)


def no_holds(ld, fo):
    """Nobody holding anybody: the leader has no @wait standing, the follower owes no @ok."""
    x = fo.b.x
    return (not ld.s.remote.holding() and not ld.s.comeback.holding() and not getattr(x, "_sent_wait", False)
            and not x.__dict__.get("_hold_reasons"))


def holds_txt(ld, fo):
    x = fo.b.x
    return (f"leader holds {dict(ld.s.remote.holds)} comeback {ld.s.comeback.holding()}; follower sent_wait "
            f"{getattr(x, '_sent_wait', None)} reasons {x.__dict__.get('_hold_reasons')}")


def neighbour(w, room, avoid=()):
    """The nearest room off the loop (so the leader walking it doesn't pick them up by chance) — where a fear
    sends you running."""
    avoid = set(avoid) | {A} | {tuple(e.to) for e in w.route(A, B) + w.route(B, A)}
    seen, todo = {tuple(room)}, [tuple(room)]
    while todo:
        r = w.room(todo.pop(0))
        for d, e in sorted(r.exits.items(), key=lambda kv: str(kv[0])):
            if e.kind != "normal" or not e.to or tuple(e.to) in seen or not w.room(e.to):
                continue
            if tuple(e.to) not in avoid:
                return tuple(e.to)
            seen.add(tuple(e.to))
            todo.append(tuple(e.to))
    return None


def back_on(what, ld, fo, wait, limit):
    """Wait until they're together, following, walking and nobody holds anybody; check it took under `limit` s."""
    t1 = time.time()
    good = ps.run([ld, fo], wait, lambda: together(ld, fo) and following(ld, fo) and ld.b.walking
                  and time.time() - t1 > 5 and no_holds(ld, fo))
    took = time.time() - t1
    check(f"{what}: together, following, walking, nobody held in {took:.0f} s"
          + ("" if good else f" ({holds_txt(ld, fo)}; together {together(ld, fo)}, following {following(ld, fo)}, "
                             f"walking {ld.b.walking})"), good and took < limit)


def want(n):
    return not ONLY or str(n) in ONLY


A, B = (1, 1), (1, 20)
BASE = int(os.environ.get("PORT", 2671))


def start(port, **fcfg):
    sim = ps.server(port, A)
    ld = ps.Char(sim, "Miserable", "Revolution")
    fo = ps.Char(sim, "Revolution", "Miserable", **fcfg)
    ps.form_party(ld, fo)
    ld.b.start_path(loop(ld.s.world, A, B), loop=True)
    ps.run([ld, fo], 4)
    return sim, ld, fo


def fear(sim, ld, fo, broken):
    """The follower is confused and runs off the loop (the party broken or not). Where it ran to."""
    p = fo.p()
    away = neighbour(ld.s.world, tuple(p.room))
    p.push(["You are confused!"])
    ps.run([ld, fo], 1)
    p.room = away
    p.push(["You run away in fear!", sim.render(p)])
    if broken:
        sim.drop_follower(p)
    return away


# ---- 1. fear: the follower runs off confused (still in the party), '@wait (confused)', then it wears off
if want(1):
    sim, ld, fo = start(BASE + 0)
    fear(sim, ld, fo, broken=False)
    ps.run([ld, fo], 12, lambda: ld.said("Holding for Revolution"))
    check(f"fear: the follower told the leader to wait (confused) ({fo.said('to wait')[:1]})",
          fo.said(r"to wait \(.*confused"))
    check(f"…the leader holds ({ld.said('Holding for')[:1]})", ld.said("Holding for Revolution"))
    ps.run([ld, fo], 8)
    fo.p().push(["You are no longer confused."])
    back_on("…worn off", ld, fo, 90, 70)
    check(f"…@ok sent ({fo.said('@ok')[:1]})", fo.said("Told Miserable @ok"))
    close(ld, fo)

# ---- 2. fear that breaks the party, and the confusion wears off with no message (60 s at most)
if want(2):
    sim, ld, fo = start(BASE + 1)
    away = fear(sim, ld, fo, broken=True)
    back_on("fear + party broken, silent wear-off", ld, fo, 120, 100)
    check(f"…the @where answer was the room they ran to ({ld.said('Revolution is at')[:1]}, ran to {away})",
          ld.said(f"Revolution is at {away[0]}/{away[1]}") and not ld.said("still isn't with us"))
    close(ld, fo)

# ---- 3. a sinkhole / vortex: flung far away, the party broken
if want(3):
    sim, ld, fo = start(BASE + 2)
    p = fo.p()
    p.room = (1, 143)
    p.push(["The ground gives way beneath you!", sim.render(p)])
    sim.drop_follower(p)
    back_on("sinkhole", ld, fo, 120, 90)
    close(ld, fo)

# ---- 4. the follower's line drops (auto reconnect): back in, invited, walking on
if want(4):
    sim, ld, fo = start(BASE + 3, auto_reconnect=True, reconnect_delay=10)
    fo.s.telnet.sock.shutdown(socket.SHUT_RDWR)
    back_on("follower drop", ld, fo, 120, 80)
    close(ld, fo)

# ---- 5. the follower is resting (@wait) when its line drops: the leader waits for it, the hold doesn't outlive it
if want(5):
    sim, ld, fo = start(BASE + 4, auto_reconnect=True, reconnect_delay=10, auto_rest=True, hangup_low_hp=False)
    fo.p().hp = 40
    fo.s.send("")
    ps.run([ld, fo], 20, lambda: ld.said("Holding for Revolution"))
    check(f"resting follower: the leader holds ({ld.said('Holding for')[:1]})", ld.said("Holding for Revolution"))
    fo.p().hp = fo.p().max_hp
    fo.s.telnet.sock.shutdown(socket.SHUT_RDWR)
    back_on("…dropped mid-rest", ld, fo, 150, 60)
    check(f"…the leader waited for the dropped member, didn't search the trail for them "
          f"({ld.said('dropped|along our way back')[:2]})",
          ld.said("Revolution dropped") and not ld.said("couldn't find Revolution along our way back"))
    close(ld, fo)

# ---- 6. the leader's line drops: back in, re-invites, the loop carries on
if want(6):
    sim, ld, fo = start(BASE + 5)
    ld.st.auto_reconnect, ld.st.reconnect_delay = True, 10
    ld.s.telnet.sock.shutdown(socket.SHUT_RDWR)
    back_on("leader drop", ld, fo, 120, 80)
    close(ld, fo)

print("ALL PASS" if ok else "SOME FAILED", flush=True)
os._exit(0 if ok else 1)
