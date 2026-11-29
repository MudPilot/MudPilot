"""0.8.227.12 (Dan: "this dont show quest progress very well" — Window → Quests). The questflags pages' 'N(v) ...'
lines get ✓ (done) and ► (where you are, from your flag in the last 'abil'), with a 'Where you are' list on top.
Also: the page capture stops at the next command (an 'abil' or 'par' got kept as part of the page) and at the room,
and Quests.note_sent runs for every command (it had slipped inside the summoning branch, so nothing was read)."""
import os, sys, tempfile, json
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_quest_progress"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
Q = s.quests
Q.save = lambda: None
Q.pages = {}
class T:
    connected = True
    def send_line(self, c): pass
    def __getattr__(self, k): return lambda *a, **kw: None
s.telnet = T()
# capture: sent through Session.send (the summoning branch used to swallow it)
s.send("? questflags")
check("? questflags starts a page via Session.send", Q._cur == "? questflags")
for ln in ["? questflags", "", "Evil Alignment Quest", "", "5th Evil", "level 50 175 million exp", "",
           "128(14) 'Ask Enigma Lord balthazar'. (Enigma Lord)", "128(15) 'desecrate altar' in room 'The Arlysian Temple'.",
           "128(16) 'Ask Enigma Lord deed'. (Enigma Lord)", "", "High Druid Quest.  Level 12 restricted", "",
           "129(1) High Druid quest. Reward 70(1).", "129(2) High Druid quest completed. Reward 70(1)", "",
           "Rotting Glade, Trail Junction", "Also here: Revolution.", "Obvious exits: south, northeast"]:
    Q.feed_line(ln)
pg = Q.pages.get("? questflags", {}).get("lines") or []
check(f"the room after the page isn't kept ({pg[-2:]})", pg and not any("Rotting Glade" in x or "Obvious" in x for x in pg))
check("…the page ended", Q._cur is None)
s.send("? questlist2")
Q.feed_line("Level 20")
s.send("par")
Q.feed_line("The following people are in your travel party:")
check("another command ends the page (par isn't part of it)",
      Q.pages.get("? questlist2", {}).get("lines") == ["Level 20"] and Q._cur is None)
check("fetch reads abil after the pages", Q.__class__.fetch_all(Q) is None and Q._queue[-1] == "abil")
Q._queue = []
# progress
s.state.abil_rows[("granted", 128)] = (15, 1.0)
s.state.abil_rows[("granted", 129)] = (2, 1.0)
s.state.abil_names = {128: "EvilQuest", 129: "HighDruid"}
p = Q.progress()
check(f"EvilQuest 15: at the 128(15) step ({p.get(128)})", p[128]["at"] == 15 and "desecrate altar" in p[128]["text"]
      and p[128]["head"] == "5th Evil")
check("HighDruid 2: the 'completed' line", p[129]["at"] == 2 and "completed" in p[129]["text"])
s.state.abil_rows[("granted", 128)] = (21, 1.0)
check("a value between listed steps: the last one under it", Q.progress()[128]["at"] == 16)
s.state.abil_rows[("granted", 128)] = (15, 1.0)
# the window
import tkinter as tk
from mudpilot.windows import QuestsPane
root = tk.Tk(); root.withdraw()
class App: pass
app = App(); app.s = s
pane = QuestsPane(root, app)
txt = pane.txt.get("1.0", "end")
check("'Where you are' on top", txt.startswith("Where you are"))
check("…EvilQuest's step", "► EvilQuest (128) = 15 — 5th Evil: 128(15) 'desecrate altar'" in txt)
check("…HighDruid shown as done", "✓ HighDruid (129) = 2" in txt)
check("in the page: ✓ before your step, ► at it", "✓ 128(14)" in txt and "► 128(15)" in txt and "  128(16)" in txt)
pane.q.set("enigma")
txt = pane.txt.get("1.0", "end")
check("Find still filters", "128(16)" in txt and "128(15)" not in txt.split("questflags")[-1])
root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
