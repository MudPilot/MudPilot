"""The usual junk (0.8.227.17, Dan): stones, crimson scale, blackwood cudgel, arlysian rod, chest junk — dropped by
default, never picked up; your own item rule wins; the box off = left alone."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
check("off by default for new profiles (Dan, 2026-12-09: nothing is junk at level 1)", not st.drop_default_junk)
st.drop_default_junk = True
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
for n in ("diamond", "2 amethyst stones", "opaline crystal", "crimson scalemail tunic", "blackwood cudgel",
          "arlysian rod", "piece of jade"):
    check(f"{n}: drop", b.item_rule(n).get("drop"))
for n in ("diamond-encrusted ring", "crimson bracers", "emerald-tipped crozier", "onyx earrings", "spade"):
    check(f"{n}: no rule", not b.item_rule(n))
st.item_rules = ["diamond: get"]
check("your own 'diamond: get' wins", b.item_rule("diamond") == {"get": True})
st.item_rules = []
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b.x.send = lambda c, *a, **k: sent.append(c)
gs.carrying = "You are carrying 3 gold crowns, diamond, blackwood cudgel, onyx earrings (Ears)"
gs.in_combat = False
b.x.drop_unwanted()
check(f"drops one from the pack ({sent})", any(c.startswith("drop ") for c in sent))
st.drop_default_junk = False
check("box off: no rule", not b.item_rule("diamond"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
