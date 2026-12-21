"""12-20 memory (start-up): a monster's attack_data keeps one copy of each repeated dict / list (equal to what the
map file says, key order and number types too), MME's "where it spawns" text isn't kept in memory — the map's
room panel (room_spawns) and Goto's monster search (monster_rooms) read it from the file and answer as before, and room_spawns' index is flat lists (a dict per room was ~15 MB)."""
import json, os, sqlite3, sys
os.environ["MUDPILOT_MAPFILE"] = "0"     # (this checks the in-process dicts; the shared file's views: test_ram_b3_gamefile)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.worlddb import WorldDB

fails = 0


def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
w = WorldDB(db)
con = sqlite3.connect(db)
raw = {n: a for n, a in con.execute("SELECT num, atk FROM monsters")}
con.close()
bad = [n for n, m in w.monsters.items()
       if raw.get(n) and json.dumps(m.get("attack_data")) != json.dumps(json.loads(raw[n]))]
check(f"attack_data equals the map file's for every monster ({len(bad)} differ)", not bad)
ids, tot = set(), 0


def walk(o):
    global tot
    if isinstance(o, (dict, list)):
        tot += 1
        ids.add(id(o))
        for v in (o.values() if isinstance(o, dict) else o):
            walk(v)


for m in w.monsters.values():
    walk(m.get("attack_data") or {})
check(f"attack_data shares repeated parts ({len(ids)} objects for {tot} places)", tot and len(ids) < tot * 0.5)
check("each monster still has its own attack_data dict (top level)",
      len({id(m["attack_data"]) for m in w.monsters.values() if "attack_data" in m})
      == sum(1 for m in w.monsters.values() if "attack_data" in m))
check("spawn text not kept in memory", "_summ" not in w.__dict__)
sl = [m for m in w.monsters.values() if m["name"] == "sleazy shopkeeper"]
check("monster_rooms: sleazy shopkeeper stands in 8/486", sl and ((8, 486), "stands here") in w.monster_rooms(sl[0]["num"]))
boss = next(m for m in w.monsters.values() if m.get("boss") and m.get("spawn_rooms"))
check(f"monster_rooms: a boss's spawn room from the text ({boss['name']})",
      (tuple(boss["spawn_rooms"][0]), "spawns here") in w.monster_rooms(boss["num"])
      or tuple(boss["spawn_rooms"][0]) in [k for k, _h in w.monster_rooms(boss["num"])])
wand = next((k for k in w.rooms if any(h == "wanders" for _m, h in w.room_spawns(k))), None)
check(f"room_spawns: wanderers from the group text ({wand})", wand is not None)
check("spawn index: a flat [num, how, …] list per room, not a dict per room",
      w._wander_idx and all(isinstance(v, list) and len(v) % 2 == 0 for v in w._wander_idx.values()))
print("ALL PASS" if not fails else "SOME FAILED")
sys.exit(1 if fails else 0)
