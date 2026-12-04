"""Paths with no name: MegaMUD writes many as '[][Author]' with no [code:area:room] lines (report 2026-12-03, Ajp:
the Paths list showed no names — the title was ' → '). They get MME's room names once matched, else the file name."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp()
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import read_mp, resolve_path
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
ok = True


def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)


# a room with an ordinary exit to a different room
a = b = d = None
for k, r in w.rooms.items():
    for dd, e in r.exits.items():
        if dd in ("N", "S", "E", "W") and tuple(e.to) != tuple(k) and w.room(tuple(e.to)) \
                and w.room(tuple(e.to)).name != r.name and not getattr(e, "door", None):
            a, b, d = tuple(k), tuple(e.to), dd
            break
    if a:
        break
H = lambda k: w.room(k).mega_hash
tmp = tempfile.mkdtemp()


def write(fn, text):
    p = os.path.join(tmp, fn)
    with open(p, "w", encoding="latin-1", newline="\r\n") as f:
        f.write(text)
    return p


# no name, no labels (like AFGHAFVT.mp from a real paths folder)
p1 = write("AFGHAFVT.mp", f"[][Winterhawk]\n{H(a)}:{H(b)}:1:-1:0:::\n{H(a)}:0000:{d.lower()}\n")
mp = read_mp(p1)
check(f"unmatched: titled by its file name ({mp.title!r})", mp.title == "AFGHAFVT")
check(f"matched to the map ({mp.resolve_note})", resolve_path(w, mp, hint=a))
check(f"matched: MME's room names ({mp.title!r})", mp.title == f"{w.room(a).name} → {w.room(b).name}")
check("the file's own labels are left alone (Goto list uses them)", mp.start_label == "" and mp.end_label == "")

# the file's labels still win
p2 = write("LABELLED.mp", f"[][x]\n[AAAA:Town:Start here]\n[BBBB:Town:End there]\n{H(a)}:{H(b)}:1:-1:0:::\n"
                          f"{H(a)}:0000:{d.lower()}\n")
mp2 = read_mp(p2); resolve_path(w, mp2, hint=a)
check(f"labels win ({mp2.title!r})", mp2.title == "Start here → End there")

# a named path keeps its name
p3 = write("NAMED.mp", f"[My path][x]\n{H(a)}:{H(b)}:1:-1:0:::\n{H(a)}:0000:{d.lower()}\n")
check("a name wins", read_mp(p3).title == "My path")

# a loop with no labels
back = {"N": "s", "S": "n", "E": "w", "W": "e"}[d]
p4 = write("NOLBLOOP.mp", f"[][x]\n{H(a)}:{H(a)}:2:-1:0:::\n{H(a)}:0000:{d.lower()}\n{H(b)}:0000:{back}\n")
mp4 = read_mp(p4)
check(f"unmatched loop: file name ({mp4.title!r})", mp4.is_loop and mp4.title == "NOLBLOOP")
if resolve_path(w, mp4, hint=a):
    check(f"matched loop: 'Loop @ room' ({mp4.title!r})", mp4.title == f"Loop @ {w.room(a).name}")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
