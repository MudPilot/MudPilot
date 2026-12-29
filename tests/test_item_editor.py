"""Game Data → Items → Add item / Edit item (Dan, 12-29: "let's build full item editor").

A board's own item details sit on top of the map data (shared\\boards\\<board>\\item_edits.json): an added item
(the 'lootbox of rage' Paradigm has and MME doesn't) and a changed map item both reach world.gear / world.items /
item_names, survive a fresh map load, can be put back, a name clash is refused, an added item the map later gets is
set aside, another character's save is picked up, and the editor window saves what's typed in it."""
import os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")

from mudpilot import config
root = tempfile.mkdtemp()
config.SHARED_DIR = os.path.join(root, "shared")
from mudpilot import itemedits as E
from mudpilot import gearcalc as G
from mudpilot.worlddb import WorldDB

fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails += 1


DB = os.path.join(HERE, "mudpilot", "bundled", "Paradigm.db")
BOARD = "Paradigm"
w = WorldDB(DB)
bs = w.item_names["broadsword"]["num"]
orig_enc = w.gear[bs]["Encum"]

# 1. add an item the map hasn't got
num = E.save(w, BOARD, None, {"name": "lootbox of rage", "ItemType": 8, "Encum": 12, "Price": 3, "Currency": 2})
check(num >= E.ADDED_BASE and w.gear_named("lootbox of rage").get("Encum") == 12, "added item is in the map data")
check(w.item_names["lootbox of rage"]["encum"] == 12 and w.items[num]["price"] == 3, "…and in items / item_names")
check(E.is_added(w, num) and not E.is_edited(w, num), "…marked added")
try:
    G.describe(w, w.gear[num])
    check(True, "gear description works for an added item")
except Exception as ex:
    check(False, f"gear description works for an added item ({ex})")

# 2. change a map item: only the changed fields are kept
vals = E.details(w, bs)
vals.update({"Encum": 50, "abils": {**vals["abils"], 88: 5}})
E.save(w, BOARD, bs, vals)
check(w.gear_named("broadsword")["Encum"] == 50 and w.items[bs]["encum"] == 50, "edit reaches gear and items")
check(w.gear[bs]["abils"].get(88) == 5, "edited ability is there")
saved = E.load(BOARD)[bs]
check(set(saved) - {"saved"} == {"Encum", "abils"}, f"only the changed fields saved ({sorted(saved)})")
check(E.is_edited(w, bs) and E.map_value(w, bs, "Encum") == orig_enc, "map's value still known")

# 3. a fresh map load (re-import / restart) gets both back
w2 = WorldDB(DB)
n, aside = E.apply(w2, BOARD)
check(n == 2 and not aside, f"fresh load applies both ({n}, {aside})")
check(w2.gear_named("broadsword")["Encum"] == 50 and w2.gear_named("lootbox of rage")["ItemType"] == 8,
      "fresh load has the details")
E.apply(w2, BOARD)
check(w2.gear_named("broadsword")["Encum"] == 50 and len([i for i in w2.items if i >= E.ADDED_BASE]) == 1,
      "applying twice changes nothing")

# 4. name clash / no name refused
for bad, what in (({"name": "Broadsword"}, "name clash"), ({"name": "  "}, "empty name")):
    try:
        E.save(w, BOARD, None, bad)
        check(False, f"{what} refused")
    except ValueError:
        check(True, f"{what} refused")

# 5. rename a map item
vals = E.details(w, bs)
vals["name"] = "great broadsword of testing"
E.save(w, BOARD, bs, vals)
check("broadsword" not in w.item_names and w.item_names["great broadsword of testing"]["num"] == bs, "rename")

# 6. put it back to the map
E.remove(w, BOARD, bs)
check(w.gear[bs]["Encum"] == orig_enc and w.item_names.get("broadsword", {}).get("num") == bs
      and not E.is_edited(w, bs) and bs not in E.load(BOARD), "put back to the map's details")

# 7. another character saves: refresh picks it up; delete an added item
E.save(w2, BOARD, None, {"name": "token of fury", "ItemType": 10, "Encum": 1})
w.__dict__["_item_edits_at"] = 0
w.__dict__["_item_edits_mt"] = -1
check(E.refresh(w, BOARD) and "token of fury" in w.item_names, "another character's save picked up")
E.remove(w, BOARD, w.item_names["lootbox of rage"]["num"])
check("lootbox of rage" not in w.item_names and num not in w.gear, "added item deleted")

# 8. an added item the map now has is set aside
ed = E.load(BOARD)
ed[E.ADDED_BASE + 50] = {"added": True, "name": "torch", "Encum": 1}
E._write(BOARD, ed)
w3 = WorldDB(DB)
n, aside = E.apply(w3, BOARD)
check(aside == ["torch"] and w3.gear_named("torch").get("num", 0) < E.ADDED_BASE, "map's own item wins")

# 9. a damaged file never stops loading
open(E.path(BOARD), "w").write("{not json")
w4 = WorldDB(DB)
check(E.apply(w4, BOARD) == (0, []), "damaged file = no edits")

# 10. the editor window
try:
    import tkinter as tk
    rt = tk.Tk(); rt.withdraw()
except Exception as ex:
    rt = None
    print(f"SKIP editor window ({ex})")
if rt is not None:
    from mudpilot.itemeditor import ItemEditor

    class S:
        world, logs = w4, []
        settings = type("C", (), {"board": BOARD})()

        def log(self, m):
            self.logs.append(m)
    app = type("A", (), {"s": S()})()
    got = []
    ed_ = ItemEditor(rt, app, None, on_saved=got.append, name="lootbox of rage")
    ed_.type_v.set("Container"); ed_._type_changed()
    ed_.vars["Encum"].set("7"); ed_.vars["Price"].set("2"); ed_.cur_v.set("gold")
    ed_.ab_pick.set(next(k for k in ed_._ab_by_label if k.endswith("(88)"))); ed_.ab_val.set("10"); ed_._ab_add()
    ed_.vars["classes"].set("Mage, Warrior")
    ed_._save()
    g = w4.gear_named("lootbox of rage")
    check(got and g.get("Encum") == 7 and g.get("ItemType") == 8 and g["abils"].get(88) == 10
          and w4.items[got[0]]["currency"] == 2 and len(g.get("classes") or []) == 2, f"editor adds ({g})")
    hb = w4.item_names["holy broadsword"]["num"] if "holy broadsword" in w4.item_names else \
        next(n for n, x in w4.gear.items() if int(x.get("ItemType") or 0) == 1 and n < E.ADDED_BASE)
    before = dict(w4.gear[hb])
    ed2 = ItemEditor(rt, app, hb, on_saved=got.append)
    ed2.vars["ArmourClass"].set("1.5")
    ed2._save()
    check(w4.gear[hb]["ArmourClass"] == 15 and set(E.load(BOARD)[hb]) - {"saved"} == {"ArmourClass"},
          "editor changes one field of a weapon, nothing else")
    check(all(w4.gear[hb].get(k) == before.get(k) for k in before if k not in ("ArmourClass",)),
          "the rest of the weapon unchanged")
    rt.destroy()

shutil.rmtree(root, ignore_errors=True)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
