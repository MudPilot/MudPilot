"""Perf caches (2026-11-29 bug hunt): the answers must be exactly what the old full scans gave, and must change when what
they depend on changes (pack, item rules, junk box, spell list)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, gearswap
from mudpilot.session import Session
from mudpilot.gamestate import worn_list, parse_item_list
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

w = WorldDB(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled",
                         "Paradigm.db"))

# boss_named: same record as the old scan of every monster, for every name
def old_boss(name):
    n = (name or "").strip().lower()
    hits = [m for m in w.monsters.values() if m["name"].lower() == n]
    hits.sort(key=lambda m: (not m.get("boss"), not m.get("spawn_rooms"), not m.get("in_game"), -m["exp"]))
    return hits[0] if hits else None
names = {m["name"] for m in w.monsters.values()} | {"nobody at all", ""}
check(f"boss_named = old scan for all {len(names)} names", all(w.boss_named(n) is old_boss(n) for n in names))

# gearswap._abils: same gear record as the old scan of every item
def old_abils(name):
    num = next((n for n, it in w.items.items() if (it.get("name") or "").lower() == name), None)
    return w.gear.get(num) if num is not None and getattr(w, "gear", None) else None
inames = {(it.get("name") or "").lower() for it in w.items.values()} | {"no such thing"}
check(f"gearswap._abils = old scan for all {len(inames)} items",
      all(gearswap._abils(w, n) is old_abils(n) for n in inames))

# pack parsers: copies, so a caller changing its list can't change the next answer
txt = "You are carrying 3 gold crowns, diamond, rope and grapple, onyx earrings (Ears), vortex staff (Weapon Hand)"
a = parse_item_list(txt); a.append((9, "junk")); b = parse_item_list(txt)
check(f"parse_item_list hands out copies ({len(b)} items)", (9, "junk") not in b and len(b) == 5)
a = worn_list(txt); a.clear()
check("worn_list hands out copies", worn_list(txt) == [("onyx earrings", "Ears"), ("vortex staff", "Weapon Hand")])

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st)
s._no_log_file = True
bot, gs = s.bot, s.state

# spells.find by full name: first learnable one, else the first
sb = s.spellbook
def old_find_name(n):
    for sp in sb.world.spells.values():
        if (sp.get("Name") or "").lower() == n and int(sp.get("Learnable") or 0):
            return sp
    return next((sp for sp in sb.world.spells.values() if (sp.get("Name") or "").lower() == n), None)
snames = {(sp.get("Name") or "").lower() for sp in sb.world.spells.values()}
bad = [n for n in snames if n and not sb.resolve(n) and sb.find(n) is not old_find_name(n)]
check(f"spellbook.find by name = old scan ({len(snames)} names)", not bad)
check("unknown spell name -> None", sb.find("zzz no such spell") is None)

# known_spell_dicts: follows the spell list when it's replaced
st.known_spell_rows = []; st.known_spells = ["mmis"]
k1 = [sp.get("Short") for sp in s.known_spell_dicts()]
st.known_spells = ["mmis", "fbal"]
k2 = [sp.get("Short") for sp in s.known_spell_dicts()]
check(f"known spells follow a new list ({k1} -> {k2})", len(k2) == len(k1) + 1)
l = s.known_spell_dicts(); l.clear()
check("known_spell_dicts hands out copies", len(s.known_spell_dicts()) == len(k2))

# item_rule memo: follows the rules and the junk box
st.drop_default_junk = True; st.item_rules = []
check("diamond is junk", bot.item_rule("diamond").get("drop"))
st.item_rules = ["diamond: get"]
check("a new rule wins straight away", bot.item_rule("diamond") == {"get": True})
st.item_rules = []; st.drop_default_junk = False
check("junk box off: no rule", not bot.item_rule("diamond"))
st.drop_default_junk = True
check("cudgel is junk", bot.item_rule("blackwood cudgel").get("drop"))
st.loot_items = list(st.loot_items or []) + ["blackwood cudgel"]
check("...until it's on the Loot list (asked live, not remembered)", not bot.item_rule("blackwood cudgel"))
st.loot_items = st.loot_items[:-1]

# drop_unwanted: follows the pack
sent = []
bot.x.send = lambda c, *a, **k: sent.append(c)
gs.in_combat = False
gs.carrying = "You are carrying 3 gold crowns, onyx earrings (Ears)"
bot.x.drop_unwanted()
check(f"nothing to drop ({sent})", not sent)
gs.carrying = "You are carrying 3 gold crowns, blackwood cudgel, onyx earrings (Ears)"
bot.x.drop_unwanted()
check(f"a new cudgel in the pack is dropped ({sent})", len(sent) == 1 and "blackwood cudgel" in sent[0])
st.item_rules = ["blackwood cudgel: keep 1"]
sent.clear(); bot._cool.pop("dropitem_blackwood cudgel", None)
bot.x.drop_unwanted()
check(f"...but not with 'keep 1' ({sent})", not sent)
st.item_rules = []
sent.clear(); bot._cool.pop("dropitem_blackwood cudgel", None)
bot.x.drop_unwanted()
check(f"...and again once the rule is gone ({sent})", len([c for c in sent if c.startswith("drop ")]) == 1)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
