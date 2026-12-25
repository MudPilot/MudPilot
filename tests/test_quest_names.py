"""Quest guide names (Dan, 12-24): the quest's name, not 'quest flag 134'; the good / neutral / evil quest for your own
side only; class quests only for their classes (quest_guide's own class filter)."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot.worlddb import WorldDB
from mudpilot.questnames import title, for_alignment
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Stock.db"))
check(f"134 ({title(w, 134)})", title(w, 134) == "Sunstone wristband quest (flag 134)")
check(f"133 ({title(w, 133)})", title(w, 133).startswith("Feather quest"))
check(f"126 ({title(w, 126)})", title(w, 126) == "Good quest (flag 126)")
check(f"the game's name, same words: not repeated ({title(w, 126, 'GoodQuest')})", title(w, 126, "GoodQuest") == "Good quest (flag 126)")
check(f"the game's name, different: kept ({title(w, 134, 'DaoLordQuest')})", title(w, 134, "DaoLordQuest") == "Sunstone wristband quest (DaoLordQuest, flag 134)")
check(f"a class quest names its classes ({title(w, 70)})", "Priest, Mage, Druid" in title(w, 70))
check(f"named from its NPC ({title(w, 57)})", title(w, 57).startswith("Gaunt one temple master's quest"))
check("good character: good quest only", for_alignment(w, 126, "Saint") and not for_alignment(w, 127, "Saint")
      and not for_alignment(w, 128, "Good"))
check("evil: evil quest", for_alignment(w, 128, "Outlaw") and not for_alignment(w, 126, "Villain"))
check("neutral: neutral quest", for_alignment(w, 127, "Neutral") and not for_alignment(w, 126, "Neutral"))
check("not known yet: all show", for_alignment(w, 126, "") and for_alignment(w, 128, ""))
check("other quests always show", for_alignment(w, 134, "Saint"))
p = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
check(f"Paradigm darkbane ({title(p, 205)})", title(p, 205).startswith("Darkbane quest"))
from mudpilot.questnames import part_of
check(f"alignment rewards ({title(w, 70)})", title(w, 70).startswith("Spellcasting reward (alignment quests)"))
check(f"ice sorceress ({title(w, 125)})", title(w, 125) == "Ice sorceress quest (flag 125)")
check(f"MME's quest name made readable ({title(w, 129)})", title(w, 129) == "Dark druid quest (flag 129)")
check(f"good quest parts ({part_of(w, 126, 3)}, {part_of(w, 126, 8)}, {part_of(w, 126, 20)})",
      part_of(w, 126, 3) == "Part 1 (level 10+)" and part_of(w, 126, 8) == "Part 2 (level 20+)"
      and part_of(w, 126, 20) == "Part 4 (level 40+)")
check(f"evil part from its level ({part_of(w, 128, 13)})", part_of(w, 128, 13) == "Part 4 (level 40+)")
check("other quests have no parts", part_of(w, 134, 5) == "")
check(f"Paradigm reward item kept over MME's word ({title(p, 212)})", title(p, 212).startswith("Royal insignia quest"))
# race-locked steps (flag 57: Gaunt Ones, race 13) hidden for other races (12-24)
from types import SimpleNamespace
from mudpilot.panes2 import quest_guide
st_ = SimpleNamespace(abil_rows={}, abil_names={}, level=30, alignment="", race="", char_class="")
cfg_ = SimpleNamespace(known_abils={}, char_level=30)
w.char = {"class": None, "race": 2}
check("a dwarf doesn't see the Gaunt Ones' quest", not quest_guide(w, st_, cfg_, 57))
w.char = {"class": None, "race": 13}
check("a gaunt one does", bool(quest_guide(w, st_, cfg_, 57)))
# sunstone at flag 2: get the heavy box from Tolgard first, then Meia — one line each (Dan 12-24)
w.char = {"class": None, "race": None}
st2 = SimpleNamespace(abil_rows={("granted", 134): (2, 0)}, abil_names={}, level=30, alignment="", race="", char_class="")
g134 = quest_guide(w, st2, cfg_, 134)
nows = [x["how"] for x in g134 if x["state"] == "now"]
check(f"next: the box, then Meia ({nows})", nows == ["get the heavy box: 'ask Tolgard favour'",
                                                     "talk to Meia about 'tolgard' (or 'box', 'package')"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
