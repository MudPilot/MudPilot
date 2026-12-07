"""Bug hunt 2026-12-06 (map_goto_ui): the pathing tools you click.
- Record Path / Loop: two rooms in one network read were filled in by the shortest way (the wrong side of a square);
  a jump it can't explain was logged every tick.
- A saved path you made knows its rooms; matched again from hashes at the next start it could land on a look-alike twin.
- Loop builder / Best spots' built loops went in a "MudPilot" folder.
- Goto: Remove / Rename on MME shop & NPC rows did nothing; 'Add to my list as…' on a Rooms.md room did nothing."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.megamud_files import path_from_route, resolve_path, MPath, Step
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp()
config.board_dir = lambda b: tmp
config.paths_dir = lambda b: os.path.join(tmp, "paths")
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_combat = st.auto_rest = st.auto_bless = st.auto_heal = False
WP = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
s = Session(st, world_path=WP); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, w, rr = s.state, s.world, s.routerec
WORDS = {"N": "north", "S": "south", "E": "east", "W": "west", "NE": "northeast", "NW": "northwest",
         "SE": "southeast", "SW": "southwest", "U": "up", "D": "down"}
def show(key):
    r = w.rooms[key]
    g.candidates = [key]
    s._line([("[HP=300/MA=250]:" + r.name, Style())])
    s._line([("Obvious exits: " + (", ".join(WORDS[d] for d in r.exits if d in WORDS) or "none"), Style())])
    g.candidates = [key]

# ---- 1. a square A→B→C and A→D→C: walking the D side, both rooms arrive before the next tick
def square():
    for a, ra in sorted(w.rooms.items()):
        if a[0] != 1:
            continue
        for d1, e1 in ra.exits.items():
            if e1.kind != "normal" or d1 not in WORDS:
                continue
            for d2, e2 in w.rooms[e1.to].exits.items():
                if e2.kind != "normal" or d2 not in WORDS or e2.to == a:
                    continue
                for d3, e3 in ra.exits.items():
                    if d3 == d1 or e3.kind != "normal" or d3 not in WORDS or e3.to in (e1.to, e2.to):
                        continue
                    if any(e4.to == e2.to and e4.kind == "normal" for e4 in w.rooms[e3.to].exits.values()):
                        return a, e1.to, e2.to, e3.to
A, B, C, D = square()
for via in (B, D):
    show(A); s.bot.tick()
    rr.start_rec("path")
    show(via); show(C)                    # one network read, one tick
    s.bot.tick()
    check(f"recorded the side walked ({via}): {rr.rooms}", rr.rooms == [A, via, C])
    rr.cancel()
far = next(k for k in sorted(w.rooms) if k[0] == 2)
show(A); s.bot.tick(); rr.start_rec("path"); n0 = len(logs)
show(far)
for _ in range(20):
    s.bot.tick()
said = [m for m in logs[n0:] if "couldn't tell how you got" in m]
check(f"a jump it can't explain is said once, not every tick ({len(said)})", len(said) == 1)
rr.cancel()

# ---- 2. a path made on a look-alike twin keeps its rooms across a restart (and after Edit loop rewrites the file)
def twin_path():
    for k in sorted(w.rooms):
        cands = w.by_hash.get(w.rooms[k].mega_hash, [])
        if len(cands) < 2 or cands[0] == k:
            continue
        cur, ex = k, []
        for _ in range(6):
            e = next((e for d, e in sorted(w.rooms[cur].exits.items()) if e.kind == "normal" and e.to in w.rooms), None)
            if e is None:
                break
            ex.append(e)
            cur = e.to
        if len(ex) < 4:
            continue
        mp = path_from_route(w, k, ex, name="Twin test")
        m2 = MPath("x", "", mp.start_hash, mp.end_hash, steps=[Step(x.hash, x.flags, x.move, list(x.pre)) for x in mp.steps])
        resolve_path(w, m2)
        if m2.resolved and m2.steps[0].room != k:
            return k, mp
    return None, None
start, mp = twin_path()
check(f"found a path whose start has a look-alike twin ({start})", mp is not None)
s.save_path(mp, "Twin_test.mp")
s2 = Session(st, world_path=WP); s2._no_log_file = True
m3 = next((p for p in s2.paths if p.filename.endswith("Twin_test.mp")), None)
check(f"after a restart it starts where it was made ({m3 and m3.steps[0].room} vs {start})",
      m3 is not None and m3.steps[0].room == start)
from mudpilot import loopedit
loopedit.apply(m3, {start: {"NOATTACK": True}})
s3 = Session(st, world_path=WP); s3._no_log_file = True
t0 = time.time()
while s3.paths_busy and time.time() - t0 < 30:
    time.sleep(0.1)
m4 = next((p for p in s3.paths if p.filename.endswith("Twin_test.mp")), None)
check(f"…and after Edit loop rewrote the file ({m4 and m4.steps[0].room})", m4 is not None and m4.steps[0].room == start)

# ---- 3. a built loop goes in its area's folder, not "MudPilot"
ra = w.rooms[A]
back = next(e for e in w.rooms[B].exits.values() if e.to == A)
fwd = next(e for e in ra.exits.values() if e.to == B)
mpb = s.loopbuilder.save({"start": A, "route": [fwd, back]}, "Built test")
head = open(mpb.filename, encoding="latin-1").read().splitlines()[1]
check(f"built loop's folder: {mpb.start_group!r} ({head})", mpb.start_group and mpb.start_group != "MudPilot"
      and ":MudPilot:" not in head)

# ---- 4. the Map's Find room: a lair monster's name finds its lairs (as Goto's search does)
from mudpilot import mapview
hits = [(l, k) for l, k in mapview.search(s, "nightshade") if l.startswith("nightshade")]
check(f"Map search 'nightshade' finds its lair rooms ({hits[:2]})",
      hits and all(any(w.monsters[n]["name"] == "nightshade" for n in w.lair_ids(k)) for _l, k in hits))

# ---- 5. Goto: Remove / Rename on MME rows; 'Add to my list as…' on a Rooms.md room
import tkinter as tk
try:
    root = tk.Tk(); root.withdraw()
except tk.TclError:
    print("ALL PASS (no display)" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
from mudpilot import gotodlg
rk = next(k for k in sorted(w.rooms) if k[0] == 1 and w.rooms[k].name and not w.rooms[k].npc)
with open(s.rooms_md_path, "w", encoding="latin-1") as f:
    f.write(f"{w.rooms[rk].mega_hash}:00000000:0:0:0:TEST:Test Area:Test Room-{rk[0]} {rk[1]}\n")
app = type("A", (), {"root": root, "s": s, "goto_room": lambda self, k: None})()
p = gotodlg.Picker(app, "goto"); root.update()
def rows():
    p.q.set(""); p.fill()
    return [(p.tree.item(gp, "text"), p.tree.item(i, "text").strip(), p._items.get(i))
            for gp in p.tree.get_children() for i in p.tree.get_children(gp)]
mme = next(r for r in rows() if "MME" in r[0])
key = mme[2][1]
s.place_rename(key, "My favourite shop")
check(f"Rename on an MME row shows the new name",
      any(r[2] == ("room", key) and r[1].startswith("My favourite shop") for r in rows()))
s.place_remove(key)
check("Remove on an MME row takes it off the list", not any(r[2] == ("room", key) for r in rows()))
s.place_add(rk, "Gear stash", "My places")
got = [r for r in rows() if r[2] == ("room", rk)]
check(f"'Add to my list as…' on a Rooms.md room: your name and folder, once ({got})",
      len(got) == 1 and got[0][1].startswith("Gear stash") and "My places" in got[0][0])
p.destroy(); root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
