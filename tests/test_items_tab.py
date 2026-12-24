"""Dan, 2026-11-01: auto-collect set in Game Data → Items, like MegaMUD (everybody's coming from MegaMUD). The Items tab's
Auto-get / Never get / Normal buttons write the Loot tab's item rules, and looting follows them."""
import os, sys, time
import tkinter as tk
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamedata import GameData
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Evolution"; st.auto_loot = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object()
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


root = tk.Tk(); root.withdraw()
app = type("A", (), {"s": s, "add_log": lambda self, m: None, "_var": lambda self, k: tk.BooleanVar(value=bool(getattr(st, k, False)))})()
gd = GameData(root, app, tab="Items")
f = gd.tabs["Items"]
def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)
tree = next(w for w in walk(f) if isinstance(w, tk.ttk.Treeview))
iid = next(i for i in tree.get_children() if tree.set(i, "Name") == "rope and grapple")
tree.selection_set(iid)
btns = {b.cget("text"): b for b in walk(f) if isinstance(b, tk.ttk.Button)}
btns["Auto-get"].invoke()
check(f"Auto-get writes a rule ({st.item_rules}) and shows it ({tree.set(iid, 'Get')})",
      "rope and grapple: get" in st.item_rules and tree.set(iid, "Get") == "auto" and st.auto_loot)
g, b = s.state, s.bot
g.candidates = [(1, 16)]
g.view = RoomView("x", {"N"}, [], [(1, "rope and grapple")], [], time.time()); g.view_seq += 1
sent.clear(); b._looted_seq = -1; b.loot()
check(f"…and looting picks it up ({sent})", any("rope and grapple" in c for c in sent))
btns["Never get"].invoke()
check(f"Never get ({st.item_rules})", st.item_rules == ["rope and grapple: never"] and tree.set(iid, "Get") == "never")
btns["Normal"].invoke()
check(f"Normal clears it ({st.item_rules})", not st.item_rules and tree.set(iid, "Get") == "")
# (a player's ask, 12-12) 'Only items I've set…' shows just the items with a rule
btns["Auto-get"].invoke()
cb = next(w for w in walk(f) if isinstance(w, tk.ttk.Checkbutton) and "Only items" in str(w.cget("text")))
n_all = len(tree.get_children())
cb.invoke()
names = [tree.set(i, "Name") for i in tree.get_children()]
check(f"Only items I've set: the rope + the shipped black star key ({names[:5]} of {n_all})",
      sorted(names) == ["black star key", "rope and grapple"])
cb.invoke()
check("…off again: the whole list", len(tree.get_children()) == n_all)
btns["Normal"].invoke()
# (Dan 12-13) the books 'pull book' hands you: a Drop button — never picked up, dropped from the pack
iid2 = next(i for i in tree.get_children() if tree.set(i, "Name") == "ancient volume")
tree.selection_set(iid2)
btns["Drop"].invoke()
check(f"Drop writes a drop rule ({st.item_rules}) and shows it ({tree.set(iid2, 'Get')})",
      "ancient volume: drop" in st.item_rules and tree.set(iid2, "Get") == "drop")
g.carrying = "You are carrying 3 gold crowns, ancient volume"; g.in_combat = False
sent.clear(); b.x._pack_memo = None; b._cool.pop("dropitem_ancient volume", None)
b.x.send = lambda c, *a, **k: sent.append(c)
b.x.drop_unwanted()
check(f"…and it's dropped from the pack ({sent})", any(c.startswith("drop") and "ancient volume" in c for c in sent))
btns["Normal"].invoke()
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
