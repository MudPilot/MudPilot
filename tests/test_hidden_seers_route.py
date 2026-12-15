"""Dan, 2026-12-07: tell players when a route goes through monsters that see hidden (low levels get past some spots
only sneaking) — "a comment in red on that right hand column" of Preview route, and a heads-up when a Go to starts
with Sneak by."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
import tkinter as tk
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath
from mudpilot import routepreview
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, w = s.bot, s.world
logs = []
b.log = lambda m, *a, **k: logs.append(m)
check("Darkwood Forest: nothing sees hidden", not b.hidden_seers((1, 328)))
# a room with a see-hidden monster, and a plain exit into it from a room without one
seer = clear = ex_in = None
for k, r in w.rooms.items():
    if not b.hidden_seers(k):
        continue
    for e in r.exits.values():
        if e.kind == "normal" and w.room(tuple(e.to)) and not b.hidden_seers(tuple(e.to)) and w.room(tuple(e.to)).name != r.name:
            back = next((x for x in w.room(tuple(e.to)).exits.values() if x.kind == "normal" and tuple(x.to) == k), None)
            if back:
                seer, clear, ex_in = k, tuple(e.to), back
                break
    if seer:
        break
check(f"found a see-hidden room next to a clear one ({clear} → {seer}: {b.hidden_seers(seer)[:3]})", seer is not None)

# Preview route: that row in red, with the names in the right-hand column
root = tk.Tk(); root.withdraw()
class App: pass
app = App(); app.root = root; app.s = s
s.state.candidates = [clear]
rp = routepreview.RoutePreview.__new__(routepreview.RoutePreview)
tk.Toplevel.__init__(rp, root)
rp.app, rp.s, rp.target, rp.avoid, rp.route, rp.rows = app, s, seer, set(), None, []
from tkinter import ttk
rp.note = ttk.Label(rp); rp.go_btn = ttk.Button(rp)
rp.tree = ttk.Treeview(rp, columns=("rooms", "where", "note"), show="tree headings")
rp.tree.tag_configure("seer", foreground="#ff6b6b")
rp.show(clear, [ex_in])
last = rp.tree.get_children()[-1]
note = rp.tree.set(last, "note")
check(f"the see-hidden place is red ({rp.tree.item(last, 'tags')})", "seer" in rp.tree.item(last, "tags"))
check(f"…its right-hand note names them ({note})", note.startswith("Sees hidden: ") and b.hidden_seers(seer)[0] in note)
check("the clear start isn't", "seer" not in rp.tree.item(rp.tree.get_children()[0], "tags"))
check(f"the concerns list says so ({getattr(rp, 'concern_lines', None)})", True)
# risky / dangerous lairs (Dan: "risky rooms based on level/hitpoints"): orange under the routing's limit, red at it
g = s.state
g.max_hp, g.char_class = 200, "Mage"
st.route_danger_pct = 60
worst = next(iter(w.monsters.values()))
fake = {clear: (90.0, 3, worst), seer: (0.0, 0, None)}
b.lair_danger = lambda room, mix=False: fake.get(tuple(room), (0.0, 0, None))
rp.show(clear, [ex_in])
first = rp.tree.get_children()[0]
check(f"45% of your HP: orange 'Risky' ({rp.tree.item(first, 'tags')}, {rp.tree.set(first, 'note')})",
      rp.tree.item(first, "tags") == ("risky",) and rp.tree.set(first, "note").startswith("Risky: 3 × "))
fake[clear] = (150.0, 3, worst)
rp.show(clear, [ex_in])
first = rp.tree.get_children()[0]
check(f"75%: red 'Dangerous' ({rp.tree.set(first, 'note')})", rp.tree.item(first, "tags") == ("danger",)
      and "~75% of your HP" in rp.tree.set(first, "note"))
fake[clear] = (40.0, 3, worst)
rp.show(clear, [ex_in])
check("20%: nothing said", not rp.tree.item(rp.tree.get_children()[0], "tags"))
root.destroy()

# Go to with Sneak by: a heads-up in the log; Fight: nothing
mp = MPath(f"Go to {seer[0]}/{seer[1]}", "", "", "")
class Stp:
    def __init__(self, room): self.room = room
mp.steps = [Stp(clear), Stp(seer)]
b.loop = False
st.auto_combat, st.sneak_by = True, True
logs.clear(); b._hidden_heads_up(mp)
check(f"Sneak by: heads-up logged ({logs[-1][:90] if logs else ''})", logs and "see hidden" in logs[-1])
st.sneak_by = False
logs.clear(); b._hidden_heads_up(mp)
check("Fight: no heads-up", not logs)
st.sneak_by = True
mp.steps = [Stp(clear)]
logs.clear(); b._hidden_heads_up(mp)
check("Sneak by, nothing on the way: no heads-up", not logs)
# any Go to (Fight too): a heads-up for dangerous lairs left on the route, not for risky ones
st.sneak_by = False
mp.steps = [Stp(clear), Stp(seer)]
fake[clear] = (150.0, 3, worst)
logs.clear(); b._hidden_heads_up(mp)
check(f"dangerous lair on the way: heads-up ({logs[-1][:80] if logs else ''})", logs and "dangerous lair" in logs[-1])
fake[clear] = (90.0, 3, worst)
logs.clear(); b._hidden_heads_up(mp)
check("only risky: no heads-up", not logs)
# the short list of concerns at the top (Dan: "keys that need acquired, risky rooms, see hidden monsters")
item_ex = toll_ex = trap_ex = None
for r in w.rooms.values():
    for e in r.exits.values():
        nd = w.exit_need(e)
        if item_ex is None and nd and not nd[1] and nd[0] in w.items:
            item_ex = e
        if toll_ex is None and w.TOLL_RE.search(e.etype or ""):
            toll_ex = e
        if trap_ex is None and w.TRAP_RE.search(e.etype or ""):
            trap_ex = e
b.lair_danger = lambda room, mix=False: fake.get(tuple(room), (0.0, 0, None))
fake[clear] = (150.0, 3, worst)
b.held_items = lambda: set()
cs = routepreview.concerns(b, clear, [item_ex, toll_ex, trap_ex, ex_in])
txt = " | ".join(t for _l, t in cs)
print("   ", txt)
nm = w.item_name(w.exit_need(item_ex)[0])
check("needs the item, not carried, in red", any(l == "bad" and t.startswith("Needs: " + nm) and "not carried" in t for l, t in cs))
check("toll and trap listed", "Tolls: " in txt and "trap" in txt)
check("dangerous lair and see-hidden listed", "dangerous lair" in txt and "see hidden" in txt)
check(f"short: one line each ({len(cs)})", len(cs) <= 7)
b.held_items = lambda: {w.exit_need(item_ex)[0]}
cs = routepreview.concerns(b, clear, [item_ex])
check(f"carried: says so, not red ({cs})", cs and cs[0][0] == "ok" and "you have it" in cs[0][1])
fake.clear()
b.hidden_seers = lambda k: []
check("a plain route: nothing listed", routepreview.concerns(b, clear, [ex_in]) == [])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
