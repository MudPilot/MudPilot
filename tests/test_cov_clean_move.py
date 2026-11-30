"""Coverage (bug hunt 2026-11-29): worlddb.clean_move / add_learned / remove_learned on a tiny hand-made map.
Found: '@do pro' / '@party look' came back as 'pro' / 'look' - the @party/@do branch skipped the NOT_MOVES check, so
a learned '@do pro' row became a 'pro' exit (the very thing 0.8.6x stopped learning). Fixed: the inner command is
cleaned the same way."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB, RoomInfo, Exit, clean_move, parse_exit, parse_action_note, megamud_exits_code
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# ---- clean_move
for mv, want in [("go vortex", "go vortex"), ("@party go vortex", "go vortex"), (".@party go vortex", "go vortex"),
                 ("@do enter pyramid", "enter pyramid"), ("N", "N"), ("pro", ""), ("look", ""), ("par", ""),
                 ("@party pro", ""), ("@do pro", ""), ("@party look", ""), ("@do @party go x", "go x"), ("@do /Bob hi", ""),
                 ("/Revolution hi", ""), ("'hello", ""), ("", ""), ("   ", ""), ("@party", ""), ("@who", ""),
                 ("search n", ""), ("ask sphinx fire", "ask sphinx fire")]:
    got = clean_move(mv)
    check(f"clean_move({mv!r}) = {want!r} (got {got!r})", got == want)

# ---- parse_exit / parse_action_note
e = parse_exit("N", "1/23 (Door)")
check("door exit", e and e.to == (1, 23) and e.door and e.kind == "door" and e.visible)
e = parse_exit("E", "2/5 (Hidden/Searchable)")
check("hidden exit not visible", e and not e.visible and e.kind == "hidden")
e = parse_exit("U", "3/7 (Text: go path, climb)")
check("text exit commands", e and e.text_commands == ["go path", "climb"] and e.accepts("CLIMB") and not e.accepts("go"))
check("0 / empty / zero room -> None", parse_exit("N", "0") is None and parse_exit("N", "") is None
      and parse_exit("N", "0/5") is None)
check("action note isn't an exit", parse_exit("S", "Action#1 [on the S exit of this room]: pull lever") is None)
an = parse_action_note("Action#2 [on the N exit of room 4/55]: push block, shove block (Item: 123)")
check(f"action note parsed ({an})", an and an[0] == "N" and an[1] == (4, 55) and an[2]["n"] == 2
      and an[2]["cmds"] == ["push block", "shove block"] and an[2]["item"] == 123)
ex = Exit("N", (1, 2), "(Hidden)", False, False, "hidden",
          [{"n": 1, "cmds": ["push onyx"], "at": [1, 9]}, {"n": 1, "cmds": ["push onyx"]}, {"n": 2, "cmds": ["pull"]}])
check(f"steps_needed: each step once, own room's first ({ex.steps_needed()})",
      [a.get("at") for a in ex.steps_needed()] == [None, None] and ex.action_cmds() == ["push onyx", "pull"])
check("exits code: hidden ignored, door doubles",
      megamud_exits_code({"N": Exit("N", (1, 2), "(Door)", True, True, "door"),
                          "S": Exit("S", (1, 3), "", True, False, "normal"),
                          "E": Exit("E", (1, 4), "(Hidden)", False, False, "hidden")}) == "00006")

# ---- add_learned / remove_learned on a tiny map
w = WorldDB(os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-such-world.db"))
for k, nm in [((1, 1), "Hall"), ((1, 2), "Cellar"), ((1, 3), "Yard")]:
    w.rooms[k] = RoomInfo(k, nm, exits={})
    w.by_name.setdefault(nm.lower(), []).append(k)
w.rooms[(1, 1)].exits = {"N": Exit("N", (1, 3), "", True, False, "normal")}
check("learn 'go hole'", w.add_learned((1, 1), "go hole", (1, 2)) and "@go hole" in w.rooms[(1, 1)].exits)
check("not twice", not w.add_learned((1, 1), "go hole", (1, 2)))
check("'@party go vortex' learned as 'go vortex'", w.add_learned((1, 2), "@party go vortex", (1, 3))
      and "@go vortex" in w.rooms[(1, 2)].exits)
check("'@do pro' never learned", not w.add_learned((1, 3), "@do pro", (1, 1)))
check("'@party look' never learned", not w.add_learned((1, 3), "@party look", (1, 2)))
check("'pro' never learned", not w.add_learned((1, 3), "pro", (1, 1)))
check("known exit not re-learned", not w.add_learned((1, 1), "N", (1, 3)))
check("unknown room", not w.add_learned((9, 9), "go x", (1, 1)))
check("new direction learned hidden", w.add_learned((1, 3), "S", (1, 2)) and not w.rooms[(1, 3)].exits["S"].visible)
check("remove learned", w.remove_learned((1, 1), "go hole", (1, 2)) and "@go hole" not in w.rooms[(1, 1)].exits)
check("forgotten: not learned again", not w.add_learned((1, 1), "go hole", (1, 2)))
check("remove via '@party' form", w.remove_learned((1, 2), "@party go vortex") and "@go vortex" not in w.rooms[(1, 2)].exits)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
