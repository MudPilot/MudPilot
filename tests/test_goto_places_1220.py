"""Bug hunt 2026-12-20 (goto_places): the Goto list's names and your own places.
- '@goto alba river confluence' / 'tree house aldreth': punctuation in a list name made @goto say "no match"
  (1,063 of the 1,658 shared Rooms.md names have a comma, brackets or a dash); the map search box the same.
- '@goto 17-1626' (the list shows rooms as 'Name-17 1626'; the Goto window already took it).
- A shop / NPC renamed in Goto wasn't found by @goto under its new name.
- Rename… on a search hit (a room not on the list) saved a name nothing showed.
- One bad 'added' row in goto_places.json (hand edit / older build) broke the whole Goto list and Remove."""
import json, os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
import mudpilot.session as sess
import mudpilot.megamud_files as mf

d = tempfile.mkdtemp()


class S(sess.Session):
    rooms_md_path = os.path.join(d, "Rooms.md")
    places_file = os.path.join(d, "goto_places.json")


open(S.rooms_md_path, "w").write("x")
st = config.Settings(); st.save = lambda: None; st.my_name = "Evolution"
s = S(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
w = s.world
h = lambda k: w.rooms[k].mega_hash
rows = [("Alba River, Confluence-14 3979", "Albion River System", (14, 3979)),
        ("Tree House (Aldreth)-1 2305", "Aldreth", (1, 2305)),
        ("Bank of Godfrey-1 297", "Silvermere", (1, 297)),
        ("Lagoon, Reef - Pool-16 2635", "Ocean", (16, 2635)), ("Lagoon, Reef, Pool-16 2633", "Ocean", (16, 2633))]
sess.read_rooms_md = None
mf.read_rooms_md = lambda p: [{"hash": h(k), "name": n, "group": g} for n, g, k in rows]
s.state.candidates = [(1, 2402)]
s.remote._goto_bg = lambda sender, key, where: f"walking to {where}"
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


g = lambda q: s.remote.c_goto("Dan", q)
r = g("alba river confluence")
check(f"no comma typed: '@goto alba river confluence' ({r})", "(14/3979)" in r)
r = g("tree house aldreth")
check(f"no brackets typed: '@goto tree house aldreth' ({r})", "(1/2305)" in r)
r = g("Alba River, Confluence")
check(f"typed as listed still works ({r})", "(14/3979)" in r)
r = g("bank of godfrey")
check(f"plain name still works ({r})", "(1/297)" in r)
r = g("Lagoon, Reef, Pool")
check(f"typed with its punctuation it's that one, not its twin without ({r})", "(16/2633)" in r)
r = g("Lagoon, Reef - Pool")
check(f"... and the other one ({r})", "(16/2635)" in r)
r = g("17-1626")
check(f"'@goto 17-1626' is a room number ({r})", "(17/1626)" in r)

# the map's search box: punctuation doesn't count either
from mudpilot import mapview
hits = mapview.search(s, "alba river confluence")
check(f"map search 'alba river confluence' ({hits[:2]})", any(k == (14, 3979) for _l, k in hits))

# a shop renamed in Goto: @goto finds it by your name
shop = next((gg, n, k) for gg, n, k in w.places() if gg == "Shops" and tuple(k) not in {x[2] for x in rows})
s.place_rename(shop[2], "My Favourite Shop")
r = g("my favourite shop")
check(f"renamed shop found by its new name ({shop[1]} {shop[2]}: {r})", f"({shop[2][0]}/{shop[2][1]})" in r)

# Rename… on a room that isn't on the list (a search hit): it goes on the list by that name
mme = {tuple(x[2]) for x in w.places()}
k = next(kk for kk in [(12, 2084), (12, 2083), (14, 3980), (14, 3981)] if kk in w.rooms and kk not in mme)
check(f"{k} not on the list to start with", k not in {tuple(x[2]) for x in s.known_rooms()})
s.place_rename(k, "Pharoah antechamber")
kr = s.known_rooms()
check(f"renamed search hit is on the list ({[x for x in kr if tuple(x[2]) == k]})",
      any(tuple(x[2]) == k and x[1] == "Pharoah antechamber" for x in kr))
# … and a removed one that's renamed comes back
s.place_remove((1, 297))
check("removed", not any(tuple(x[2]) == (1, 297) for x in s.known_rooms()))
s.place_rename((1, 297), "Godfrey's bank")
check("renamed after removing: back on the list",
      any(tuple(x[2]) == (1, 297) and x[1] == "Godfrey's bank" for x in s.known_rooms()))
# a plain rename of a listed room is still a rename (not a second entry)
s.place_rename((14, 3979), "Confluence")
kr = s.known_rooms()
check("plain rename still renames", [x[1] for x in kr if tuple(x[2]) == (14, 3979)] == ["Confluence"])

# junk rows in goto_places.json don't break the list
dd = json.load(open(S.places_file, encoding="utf-8"))
dd["added"] += [["My places", "bad", "x", 1], ["short"], 5, None, ["My places", None, 1, 2],
                ["My places", "string numbers", "2", "873"]]
dd["renamed"]["1/1"] = 7
json.dump(dd, open(S.places_file, "w", encoding="utf-8"))
try:
    kr = s.known_rooms()
    good = True
except Exception as ex:
    kr, good = [], False
    print("   ", repr(ex))
check("known_rooms with junk 'added' rows", good)
check("the good rows are still there", any(tuple(x[2]) == k for x in kr)
      and any(tuple(x[2]) == (2, 873) and x[1] == "string numbers" for x in kr))
try:
    s.place_remove(k)
    good = True
except Exception as ex:
    good = False
    print("   ", repr(ex))
check("Remove with junk rows in the file", good and not any(tuple(x[2]) == k for x in s.known_rooms()))
r = g("pharoah antechamber")
check(f"@goto with junk in the file doesn't raise ({r})", isinstance(r, str))


print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
