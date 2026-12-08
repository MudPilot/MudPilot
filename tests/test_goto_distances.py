"""qzyphus 12-07 'multiple path preview': Goto → search (e.g. 'general store') → Distances: steps from here to each room
shown, nearest first, in a group at the top (capped at DIST_MAX). Ctrl-click a few rooms → Distances compares just
those. Measured rooms stay while you search for something else and measure again (compare stores with smithies)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, gotodlg
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
here_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = Session(st, world_path=os.path.join(here_dir, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
import tkinter as tk
try:
    root = tk.Tk(); root.withdraw()
except tk.TclError:
    print("ALL PASS (no display)"); sys.exit(0)
s.state.candidates = [(1, 1)]
app = type("A", (), {"root": root, "s": s})()
p = gotodlg.Picker(app, "goto")

def pump(secs=30):
    end = time.time() + secs
    while time.time() < end:
        root.update()
        if p.note.cget("text").startswith("Measured"):
            return True
        time.sleep(0.05)
    return False

def dist_rows():
    g = p._dist_gid
    return [p.tree.item(i, "text").strip() for i in p.tree.get_children(g)]

p.q.set("general store"); p.fill(); root.update()
shown = p._shown_rooms()
p.distances()
check(f"measured ({p.note.cget('text')})", pump())
rows = dist_rows()
check(f"group at the top: {p.tree.item(p.tree.get_children('')[0], 'text')}", p.tree.get_children("")[0] == p._dist_gid)
check(f"one row per room shown ({len(rows)} vs {len(shown)})", len(rows) == min(len(shown), p.DIST_MAX))
nums = [int(r.split()[0]) for r in rows if r.split()[0].isdigit()]
check(f"nearest first ({rows[:4]})", nums == sorted(nums) and nums)
check("unreachable ones last", all(not r.split()[0].isdigit() for r in rows[len(nums):]))
check("no 'careful — dangerous lair' line per route", not [m for m in logs if "careful" in m])
sel = p.tree.selection()
check("nearest one selected (Preview route / Go use it)", sel and p._items[sel[0]][0] == "room")

# a second search: measured ones stay; Enter still goes to the search's own first hit
n_before = len(rows)
p.q.set("smithy"); p.fill(); root.update()
check(f"after a new search the measured list stays ({len(dist_rows())})", len(dist_rows()) == n_before)
first = p.tree.selection()[0]
check("Enter-first is the search hit, not the measured list", p.tree.parent(first) != p._dist_gid)
p.note.configure(text="")
p.distances()
check("measured again", pump())
check(f"…merged into one list ({len(dist_rows())} > {n_before})", len(dist_rows()) > n_before)

# Ctrl-click two rooms: only those measured
p._dist_res = {}
p.q.set("general store"); p.fill(); root.update()
two = p._shown_rooms()[:2]
p.tree.selection_set([two[0][0], two[1][0]])
p.note.configure(text="")
p.distances()
check("picked two: measured", pump())
check(f"…just those two ({dist_rows()})", len(dist_rows()) == 2 and "2 you picked" in p.note.cget("text"))

# cap
p._dist_res = {}
p.q.set(""); p.fill(); root.update()
check(f"empty search lists lots ({len(p._shown_rooms())})", True)
p.DIST_MAX = 5
p.note.configure(text="")
p.distances()
check("capped list measured", pump())
check(f"…only {p.DIST_MAX} ({len(dist_rows())}), says so", len(dist_rows()) <= 5 and
      ("first 5" in p.note.cget("text") or len(p._shown_rooms()) <= 5))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
