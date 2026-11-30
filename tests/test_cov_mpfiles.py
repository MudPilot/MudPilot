"""Coverage (bug hunt 2026-11-29): megamud_files parsing — step lines, .mp read/write round trip, Rooms.md,
resolve_path (FFFFFFFF steps, text exits) and anchor_path (re-anchoring a loop, wrap-around, wrong room)."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB, RoomInfo, Exit
from mudpilot import megamud_files as mf
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

s = mf._parse_step("0001A2B3:0040:N")
check("plain step", s and s.hash == "0001A2B3" and s.dir == "N" and s.flag("NOATTACK") and not s.pre)
s = mf._parse_step("0001a2b3:0000:north[pull lever, push block]")
check("word dir + pre-commands, hash upper-cased", s and s.move == "N" and s.pre == ["pull lever", "push block"]
      and s.hash == "0001A2B3")
s = mf._parse_step("0001A2B3:0000:go path")
check("text move kept", s and s.move == "go path" and s.dir is None)
s = mf._parse_step("0001A2B3:zz:N\x05")
check("bad flags = 0, control byte dropped", s and s.flags == 0 and s.move == "N")
check("not a step line", mf._parse_step("[Loop][Me]") is None and mf._parse_step("XYZ:0:N") is None
      and mf._parse_step("0001A2B3:0000") is None)
check("to_line round trip", mf._parse_step("0001A2B3:0402:SE[open door]").to_line() == "0001A2B3:0402:SE[open door]")

d = tempfile.mkdtemp()
p = os.path.join(d, "x.mp")
with open(p, "w", encoding="latin-1") as f:
    f.write("[My Loop][Dan]\n[ABCD:Town:Town Square]\nAAAA0001:AAAA0001:3:-1:0:golden key::\n"
            "AAAA0001:0000:N\nAAAA0002:0000:go path[light torch]\n\nAAAA0003:0000:S\n")
mp = mf.read_mp(p)
check("loop header", mp.is_loop and mp.name == "My Loop" and mp.author == "Dan" and mp.needed_item == "golden key")
check("loop end label = start label", mp.start_label == "Town Square" and mp.end_label == "Town Square"
      and mp.start_group == "Town" and mp.start_code == "ABCD")
check("3 steps", len(mp.steps) == 3 and mp.steps[1].move == "go path" and mp.steps[1].pre == ["light torch"])
p2 = os.path.join(d, "y.mp")
mf.write_mp(mp, p2)
mp2 = mf.read_mp(p2)
check("write/read round trip", [x.to_line() for x in mp2.steps] == [x.to_line() for x in mp.steps]
      and mp2.name == mp.name and mp2.start_label == mp.start_label and mp2.needed_item == mp.needed_item)
with open(p, "w", encoding="latin-1") as f:
    f.write("[][Dan]\n[A:Town:Gate]\n[B:Wild:Cave: Inner]\nAAAA0001:AAAA0009:1:-1:0:::\nAAAA0001:0000:N\n")
mp = mf.read_mp(p)
check(f"path: end label keeps a ':' in the room name ({mp.end_label!r})", not mp.is_loop and mp.end_label == "Cave: Inner"
      and mp.title == "Gate → Cave: Inner")
for bad in ("", "[x][y]\n[A:B:C]\n", "[x][y]\nAAAA0001:AAAA0001:0:-1:0:::\n"):
    with open(p, "w", encoding="latin-1") as f:
        f.write(bad)
    try:
        mf.read_mp(p)
        check(f"bad file {bad[:12]!r} raises", False)
    except ValueError:
        check(f"bad file {bad[:12]!r} raises ValueError", True)
rm = os.path.join(d, "Rooms.md")
with open(rm, "w", encoding="latin-1") as f:
    f.write("AAAA0001:0:0:0:0:TSQ:Town:Town Square\nnot a row\nAAAA0002:0:0:0:0:CV:Wild:Cave: Inner\nshort:1\n")
rows = mf.read_rooms_md(rm)
check(f"Rooms.md rows ({rows})", len(rows) == 2 and rows[1]["name"] == "Cave: Inner" and rows[0]["code"] == "TSQ")
os.makedirs(os.path.join(d, "sub"))
open(os.path.join(d, "sub", "Z.MP"), "w").close()
check("find_mp_files: subfolders, any case", len(mf.find_mp_files(d)) == 3)

# ---- resolve / anchor on a 3-room ring: A -N-> B -'go path'-> C -S-> A
w = WorldDB(os.path.join(d, "none.db"))
H = {(1, 1): "AAAA0001", (1, 2): "AAAA0002", (1, 3): "AAAA0003"}
for k, h in H.items():
    w.rooms[k] = RoomInfo(k, f"R{k[1]}", mega_hash=h, exits={})
    w.by_hash.setdefault(h, []).append(k)
w.rooms[(1, 1)].exits = {"N": Exit("N", (1, 2), "", True, False, "normal")}
w.rooms[(1, 2)].exits = {"@go path": Exit("@go path", (1, 3), "(Text: go path)", False, False, "text")}
w.rooms[(1, 3)].exits = {"S": Exit("S", (1, 1), "", True, False, "normal")}
with open(p, "w", encoding="latin-1") as f:
    f.write("[Ring][Dan]\n[A:T:R1]\nAAAA0001:AAAA0001:4:-1:0:::\n"
            "AAAA0001:0000:N\nAAAA0002:0000:go path\nFFFFFFFF:0080:hide gold\nAAAA0003:0000:S\n")
mp = mf.read_mp(p)
check(f"resolve: text exit + FFFFFFFF step ({mp.resolve_note if mf.resolve_path(w, mp) else mp.resolve_note})",
      mp.resolved and [x.room for x in mp.steps] == [(1, 1), (1, 2), (1, 3), (1, 3)]
      and mp.steps[-1].dest == (1, 1))
for x in mp.steps:
    x.room = x.dest = None
check("anchor at step 3 (wraps round the loop)", mf.anchor_path(w, mp, 3, (1, 3))
      and mp.steps[0].room == (1, 1) and mp.steps[3].room == (1, 3))
check("anchor in the wrong room fails", not mf.anchor_path(w, mp, 0, (1, 3)))
mp.end_hash = "AAAA0009"                         # not a loop now: no wrap
for x in mp.steps:
    x.room = x.dest = None
check("anchor on a path: only from j on", mf.anchor_path(w, mp, 3, (1, 3)) and mp.steps[0].room is None)
mp.steps[0].hash = "BBBB0001"
check("unknown start hash: not resolved, says why", not mf.resolve_path(w, mp) and "not found" in mp.resolve_note)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
