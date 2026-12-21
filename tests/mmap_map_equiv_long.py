"""RAM stage B1: the long route equivalence run (not part of runall — ~20-60 min). The same checks as
tests\\test_mmap_map_equiv.py with many more pairs and several seeds, on Paradigm.db and Stock.db.

python tests\\mmap_map_equiv_long.py [--pairs 400] [--seeds 3]"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_mmap_map_equiv as T  # noqa: E402


def main():
    pairs = int(sys.argv[sys.argv.index("--pairs") + 1]) if "--pairs" in sys.argv else 400
    seeds = int(sys.argv[sys.argv.index("--seeds") + 1]) if "--seeds" in sys.argv else 3
    if T.croute.lib() is None:
        print("SKIP no route_core library")
        return 0
    T.mapfile.CACHE_DIR = tempfile.mkdtemp(prefix="mp-mapcache-")
    total = 0
    for db in ("Stock", "Paradigm"):
        for s in range(seeds):
            b = T.run(db, pairs, seed=1220 + s)
            total += b.n if b else 0
    print(f"     {total} searches compared in all")
    print("ALL PASS" if not T.fails else f"{T.fails} FAILED")
    return 1 if T.fails else 0


if __name__ == "__main__":
    sys.exit(main())
