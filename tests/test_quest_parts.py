"""Dan 12-25: the alignment quests broken down by part — a row each ('3rd neutral'), ▶ Run it on it stops at the end of
that part; the quest row's name says the part even when it reads '(NeutralQuest, flag 127)'."""
import os, sys
from types import SimpleNamespace
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ["MUDPILOT_NO_RECORD"] = "1"
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
import tkinter as tk
from mudpilot.worlddb import WorldDB
from mudpilot import panes2
w = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Paradigm.db"))
w.char = {"class": None, "race": None}
def make_state(rows):
    return SimpleNamespace(abil_rows=rows, abil_names={}, level=30, alignment="Neutral", race="", char_class="")
cfg = SimpleNamespace(known_abils={}, char_level=30)
s = SimpleNamespace(world=w, state=make_state({}), settings=cfg, route_char=lambda: None,
                    questrun=SimpleNamespace(status_text=lambda: "", run=None))
root = tk.Tk(); root.withdraw()
s.state = make_state({("granted", 127): (8, 0)}); s.state.abil_names = {127: "NeutralQuest"}
started = []
s.telnet = SimpleNamespace(connected=True)
s.log = lambda m, *a, **k: None
s.questrun = SimpleNamespace(status_text=lambda: "", run=None, qname=lambda ab: "q",
                             start=lambda ab, party=True, stop_before=None, only=None: (started.append((ab, stop_before)), "")[1])
pane = panes2.QuestGuidePane(root, SimpleNamespace(s=s))
pane.fill()
rows = {i: pane.qt.item(i, "values") for i in pane.qt.get_children()}
print("   ", rows.get("127"), rows.get("127:3"))
check(f"quest row says the part ({rows.get('127', ['?'])[0]})", "part 3" in rows.get("127", [""])[0])
check(f"a row for the 3rd neutral ({rows.get('127:3')})", "127:3" in rows and "3rd neutral" in rows["127:3"][0])
check("finished parts hidden (1st, 2nd)", "127:1" not in rows and "127:2" not in rows)
check("4th still listed", "127:4" in rows)
pane.qt.selection_set("127:3"); root.update(); pane.show()
txt = pane.txt.get("1.0", "end")
check(f"right side: just part 3's steps", "summon avatar" in txt and "dark phoenix" not in txt and "pledge" not in txt)
pane._run()
sb = started and started[-1][1]
check(f"Run it on the 3rd: stops at the 4th's first step ({sb})", sb and sb[0] >= 10 and sb[1] >= 11)
# (12-25) Miserable: neutral quest at 8, alignment now Good — his neutral quest shows, not the good one
s.state = make_state({}); s.state.alignment = "Good"; s.state.abil_names = {}
cfg.known_abils = {"127": 8}
s.partysync = SimpleNamespace(quest_flags=lambda: {})
pane.fill()
ids = pane.qt.get_children()
check(f"turned Good after starting neutral: neutral shown, good not ({[i for i in ids if i.split(':')[0] in ('126', '127', '128')]})",
      "127" in ids and "126" not in ids and "128" not in ids)
v127 = pane.qt.item("127", "values")
check(f"…with a warning: too good ({v127[3][:70]})", "too good for the neutral quest" in v127[3])
pane.qt.selection_set("127"); root.update(); pane.show()
check("…and on the right", "too good for the neutral quest" in pane.txt.get("1.0", "end"))
from mudpilot.questnames import align_warning
check("evil quest while neutral: not evil enough", "not evil enough" in align_warning(w, 128, "Neutral"))
check("neutral quest while neutral: no warning", align_warning(w, 127, "Neutral") == "")
s.partysync = SimpleNamespace(quest_flags=lambda: {"Tommy": {"126": 3}})
s.state.party = {"Leader": {}, "Tommy": {}}
pane.fill()
check("…a party member on the good quest: shown too", "126" in pane.qt.get_children())
cfg.known_abils = {}
s.partysync = SimpleNamespace(quest_flags=lambda: {})
pane.fill()
check("nothing started: by alignment (Good → good quest)", "126" in pane.qt.get_children() and "127" not in pane.qt.get_children())
# (Dan 12-25) For: ▾ — tick who the run is for
pane._for_fill()
names = pane._for_names()
pane.for_vars[names[0]].set(True); pane._for_label()
check(f"For: picker ticks and labels ({pane.for_btn.cget('text')})", pane._for_picked() == [names[0]] and names[0] in pane.for_btn.cget("text"))
pane._for_clear()
check("For: cleared = whoever needs it", pane._for_picked() == [] and "whoever" in pane.for_btn.cget("text"))
root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
