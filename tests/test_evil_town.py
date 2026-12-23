"""Dan 12-22: "if there's an evil character in the party i'd like mudpilot to avoid silvermere best it can without
going crazy or wreckless" — the sewers by the Silver ganghouse instead of the streets. Town streets cost extra steps
for an evil party (worlddb.evil_town / TOWN_EXTRA); a good party routes as before. Also: dark rooms we can't see in
are 'dangerous' but aren't lairs — they no longer buy the danger detour extra rooms (the sewers did: +91)."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

TEMPLE = (1, 2189)
for board in ("Stock.db", "Paradigm.db"):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Hog"; st.char_level = 31; st.char_class = "Warrior"
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", board)); s._no_log_file = True
    b, w, g = s.bot, s.world, s.state
    g.level, g.max_hp, g.hp, g.ac = 31, 516, 516, 60
    town = b._town_rooms()
    check(f"{board}: Silvermere's streets found ({len(town)})", 150 < len(town) < 400
          and not any("sewer" in (w.rooms[k].name or "").lower() or "slum" in (w.rooms[k].name or "").lower()
                      for k in town))

    def way(align, dst):
        st.char_alignment = align
        b._danger_key = None
        w.forget_routes()
        s.route_char()
        r = w.route(TEMPLE, dst, level=31)
        return len(r), sum(1 for e in r if tuple(e.to) in town)

    for dst in [(7, 977), (6, 549)]:
        gl, gt = way("Good", dst)
        el, et = way("Villain", dst)
        check(f"{board} → {dst}: evil keeps out of town ({gt} → {et} street rooms)", et < gt)
        check(f"{board} → {dst}: ...without going crazy ({gl} → {el} steps)", el <= gl + 30)
    st.char_alignment = "Good"; s.route_char()
    check(f"{board}: a good party has no town cost", not w.evil_town)
    # a party member evil (Game Data → Players): counts too
    g.party = {"Hog": {}, "Baba": {}}
    s.players.get("Baba")["alignment"] = "Criminal"
    s.route_char()
    check(f"{board}: an evil party member counts", bool(w.evil_town))
    g.party = {}
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
