"""0.8.227.10 (Dan: "recently seen (players) would be handy too, maybe just a button to view a list to see who you
saw and where… maybe in session statistics"). Session statistics → Players seen…: who, when, where (map/room), newest
first, with a time span; double-click goes there."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
import tkinter as tk
from tkinter import ttk
from mudpilot import windows
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

now = time.time()
players = {
    "gorgon": {"name": "Gorgon", "relationship": "Enemy", "last_seen": now - 120,
               "places": [["Kingsport Harbor, Wharf", 2, now - 120, "14/702"], ["Bank of Albion", 1, now - 900, "14/1"]]},
    "sally": {"name": "Sally", "relationship": "Friend", "last_seen": now - 30,
              "places": [["Bristlewood Grove", 5, now - 30, "14/6538"]]},
    "oldtimer": {"name": "Oldtimer", "relationship": "Unknown", "last_seen": now - 3 * 86400, "places": []},
    "never": {"name": "Never", "relationship": "Unknown", "last_seen": 0},
}
rows = windows.StatsPane._seen_rows(players, now - 86400)
check(f"last 24 h: newest first, the old and never-seen left out ({[r[1] for r in rows]})",
      [r[1] for r in rows] == ["Sally", "Gorgon"])
check(f"…with where and map/room ({rows[1][3:5]})", rows[1][3:5] == ("Kingsport Harbor, Wharf", "14/702"))
check(f"…and their other places ({rows[1][5]})", rows[1][5] == "Bank of Albion ×1")
check("'All' includes the 3-day-old one", len(windows.StatsPane._seen_rows(players, 0)) == 3)

root = tk.Tk(); root.withdraw()
went = []
class Stats: elapsed = staticmethod(lambda: 7200)
class S: pass
s = S(); s.stats = Stats(); s.players = type("P", (), {"data": dict(players, revolution={"name": "Revolution", "last_seen": now, "places": [["Lagoon, Reef", 1, now, "16/2691"]]})})(); s.state = type("G", (), {"party": {"Miserable": {}, "Revolution": {}}})()
class App: pass
app = App(); app.s = s; app.goto_room = lambda k: went.append(k)
class Pane(ttk.Frame):
    _seen_rows = staticmethod(windows.StatsPane._seen_rows)
    players_seen = windows.StatsPane.players_seen
p = Pane(root); p.app = app
p.players_seen(); root.update()
top = [w for w in p.winfo_children() if isinstance(w, tk.Toplevel)][-1]
tree = [w for w in top.winfo_children() if isinstance(w, ttk.Treeview)][0]
ids = tree.get_children()
check(f"the window lists them ({[tree.item(i, 'text') for i in ids]})", list(ids) == ["sally", "gorgon"]
      and tree.item("gorgon", "text").startswith("Gorgon — 2 min ago"))
check("…Enemy tagged red", "Enemy" in tree.item("gorgon", "tags"))
combo = [w for w in top.winfo_children()[0].winfo_children() if isinstance(w, ttk.Combobox)][0]
combo.set("All"); root.update()
check(f"'All' shows the old one too ({len(tree.get_children())})", len(tree.get_children()) == 3)
tree.selection_set("gorgon")
import re as _re; root.tk.call(_re.search(r"\[(\S+)", tree.bind("<Double-1>")).group(1), "")   # the double-click handler
check(f"double-click goes there ({went})", went == [(14, 702)])
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
