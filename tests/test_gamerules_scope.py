"""12-13 (Dan): Game Data → Monsters / Items for this character, everyone on the board, or every character.
"I want Dimebag only to collect diamonds. But I want every character to attack nanati sorceress first.\""""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
root = tempfile.mkdtemp()
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(root, "data-omniv2")
from mudpilot import config, gamerules as GR
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


dime = config.Settings(); dime.save = lambda: None; dime.board = "Stock"
tommy = config.Settings(); tommy.save = lambda: None; tommy.board = "Stock"
para = config.Settings(); para.save = lambda: None; para.board = "Paradigm"
GR.RECHECK = 0
_SI = list(GR.SHIPPED_ITEM_RULES)   # (12-24: shipped item rules, lowest level)
check("nothing shared: own rules as before", GR.eff(dime, "item_rules") == _SI and GR.eff(dime, "monster_order") == {"small gibbering horror": "first"})   # (shipped default)
GR.set_layer(dime, "char", "item_rules", ["diamond: get"])
GR.set_layer(dime, "all", "monster_order", {"nanati sorceress": "first"})
check("Dimebag collects diamonds", "diamond: get" in GR.eff(dime, "item_rules"))
check("…Tommy doesn't", GR.eff(tommy, "item_rules") == _SI)
check("everyone attacks the nanati sorceress first — any board",
      all(GR.eff(c, "monster_order").get("nanati sorceress") == "first" for c in (dime, tommy, para)))
GR.set_layer(dime, "board", "monster_attitude", {"town guard": "friend"})
_sh = GR.SHIPPED["monster_attitude"]          # (MudPilot's own defaults sit under every level)
check("a board rule is only for that board", GR.eff(tommy, "monster_attitude") == {**_sh, "town guard": "friend"}
      and GR.eff(para, "monster_attitude") == _sh)
GR.set_layer(tommy, "board", "item_rules", ["rope and grapple: get, max 1"])
GR.set_layer(tommy, "char", "item_rules", ["rope and grapple: never"])
check("the character's own rule wins over the board's", GR.eff(tommy, "item_rules") == _SI + ["rope and grapple: never"])
check("…and the board's still applies to the others", "rope and grapple: get, max 1" in GR.eff(dime, "item_rules"))
GR.set_layer(tommy, "char", "monster_order", {"nanati sorceress": GR.NORMAL})
check("'normal' takes a shared rule away for one character", "nanati sorceress" not in GR.eff(tommy, "monster_order")
      and GR.eff(dime, "monster_order").get("nanati sorceress") == "first")
check("where a rule comes from", GR.source(dime, "monster_order", "Nanati Sorceress") == "all"
      and GR.source(dime, "item_rules", "diamond") == "char" and GR.source(dime, "item_rules", "rope and grapple") == "board")
# the bot reads the merged rules
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.board = "Stock"; st.item_rules = ["diamond: get"]
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
got = set(s.bot.x.collect_names())
check(f"auto-get list has the shared and own items ({got})", got >= {"diamond", "rope and grapple"})
check(f"the loot rule for a board item ({s.bot.item_rule('rope and grapple')})", s.bot.item_rule("rope and grapple"))
check("attack order read by the bot's target pick", GR.eff(s.settings, "monster_order").get("nanati sorceress") == "first")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
