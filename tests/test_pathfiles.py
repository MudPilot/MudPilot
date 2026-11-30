"""Path files (2026-11-29 bug hunt, pathfiles): a MegaMUD path bridged from a same-named twin room (hash name part
matched, exits part didn't) was learned as a real exit — 13/530 SW, 10/179 NE… failed live and stopped walks; the match
cache re-learned what resolve_path refused (3/817 'raise idol' → 13/3812); and 'i' / 'l' commands "walked" through
exits whose type text holds that letter (ELGRLOO2's last 'I' went 7/21 → 7/20). Real .mp files in tests/fixtures/mp."""
import os, sys, json, tempfile, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import read_mp, resolve_path, Step
from mudpilot.session import Session, RESOLVER_VERSION
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

FX = os.path.join(here, "tests", "fixtures", "mp")
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); w.load()
learned = []
real_add = w.add_learned
w.add_learned = lambda src, mv, dst: learned.append((tuple(src), mv.upper(), tuple(dst))) or True

def resolved(name):
    mp = read_mp(os.path.join(FX, name)); mp.filename = name
    check(f"{name} resolves", resolve_path(w, mp))
    return mp

# 1. no exits learned from a twin room
for name in ("SBSELOO2.mp", "FRZNLOOP.mp"):
    mp = resolved(name)
    check(f"{name}: twin bridges still walk the path ({len(mp.bridges)} bridges, 3-tuples)",
          mp.bridges and all(len(b) == 3 for b in mp.bridges))
learned_keys = {(a, b) for a, b, c in learned}
for bad in (((13, 530), "SW"), ((10, 179), "NE"), ((10, 301), "NW"), ((10, 300), "NW")):
    check(f"not learned: {bad[0][0]}/{bad[0][1]} {bad[1]}", bad not in learned_keys)
check("exact-hash bridge 10/216 SE still learned", ((10, 216), "SE") in learned_keys)
learned.clear()
resolved("GRVBGYMG.mp")
check(f"exact-hash bridge 1/2605 D still learned ({learned})", ((1, 2605), "D") in {(a, b) for a, b, c in learned})

# 3. 'i' / 'l' never match an exit type
mp = resolved("ELGRLOO2.mp")
check(f"ELGRLOO2's last 'I' stays put: {mp.steps[-1].room} -> {mp.steps[-1].dest}",
      mp.steps[-1].dest == mp.steps[0].room == (7, 21))
mp = resolved("ARCHSLEZ.mp")
check(f"ARCHSLEZ's last 'i' isn't a walk through 8/486's door ({mp.steps[-1].dest})",
      mp.steps[-1].dest in ((8, 486), None))
check("resolver version bumped (cached matches redone)", RESOLVER_VERSION >= 3)

# 2. the match cache (_learn_step) uses the same filters
learned.clear()
fake = types.SimpleNamespace(world=w, _learned_saved=0)
fake._unlearn_guess = lambda *a: Session._unlearn_guess(fake, *a)
mp = resolved("ARYEARIM.mp")
for stp in mp.steps:
    Session._learn_step(fake, stp)
check(f"cache: 3/817 'raise idol' not learned ({learned})", not any(m == "RAISE IDOL" for a, m, d in learned))
mp = resolved("GRVBGYMG.mp"); learned.clear()
for stp in mp.steps:
    Session._learn_step(fake, stp)
check("cache: exact 1/2605 D still learned", ((1, 2605), "D") in {(a, b) for a, b, c in learned})
learned.clear()
w.add_learned = real_add
check("setup: an old twin guess on the map", w.add_learned((13, 530), "SW", (13, 531)))
twin = Step(hash="8D405051", flags=0, move="SW"); twin.room, twin.dest = (13, 530), (13, 531)
check(f"setup: 13/530's real hash differs ({w.room((13, 530)).mega_hash})", w.room((13, 530)).mega_hash != twin.hash)
Session._learn_step(fake, twin)
check("cache: a twin's step takes the old guess off the map",
      "SW" not in w.room((13, 530)).exits and not any(tuple(x[0]) == (13, 530) for x in w.learned)
      and fake._learned_saved == -1)

# clean-up on load: listed twin guesses and room actions dropped, cross-map portals kept
w.learned = []
w.forgotten = set()
tmp = tempfile.mkdtemp()
lf = os.path.join(tmp, "learned_exits.json")
rows = [[[16, 3111], "W", [16, 3109]], [[10, 23], "NE", [10, 24]], [[3, 817], "raise idol", [13, 3812]],
        [[1, 2605], "D", [1, 9462]], [[8, 1351], "go portal", [15, 1320]]]
json.dump(rows, open(lf, "w", encoding="utf-8"))
logs = []
fk = types.SimpleNamespace(world=w, learned_file=lf, _load_forgotten=lambda: None, log=logs.append)
fk.save_learned = lambda: json.dump(w.learned, open(lf, "w", encoding="utf-8"))
Session._load_learned(fk)
kept = json.load(open(lf, encoding="utf-8"))
check(f"load: kept the exact D and the portal ({kept})",
      [[1, 2605], "D", [1, 9462]] in kept and [[8, 1351], "go portal", [15, 1320]] in kept)
check("load: dropped 16/3111 W, 10/23 NE and 'raise idol'", len(kept) == 2)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
