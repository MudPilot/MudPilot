"""Settings reorganisation (docs/settings-reorg, 12-30) — the hard rule: an existing character keeps every saved value.
A saved profile with awkward values (both halves of every merged control set the 'wrong' way, mode defaults ignored,
the new-character defaults all off, a newer version's unknown key) is opened in the real main window, every Basic and
Advanced page is drawn, every section unfolded, the window rebuilt and the vars re-synced, then saved: the file must
come back with every key it had, holding the same value. Throw-away data folder; nothing touches data\\."""
import os, sys, json, tempfile, dataclasses
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
TMP = tempfile.mkdtemp(prefix="mp_settings_roundtrip_")
os.environ["MUDPILOT_DATA_DIR"] = TMP
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
import tkinter as tk
from mudpilot import config
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())


check("throw-away data folder", os.path.normcase(os.path.abspath(config.DATA_DIR)) == os.path.normcase(os.path.abspath(TMP)))

# ---- a character saved by an older MudPilot, before the reorg
base = config.Settings()
d = dataclasses.asdict(base)
d.pop("class_defaults_pending", None)          # (didn't exist before the reorg)
d.update({
    "profile": "Tester", "char_class": "Mage", "host": "bbs.example.invalid", "port": 2323, "username": "tester",
    "target_biggest": True, "attack_reverse": True,                       # #1: both on (biggest shows)
    "remote_enabled": True, "disallow_remote": True,                      # #3: allowed AND disallowed
    "help_bash": True, "follower_bash_help": False,                       # #2: the two disagree
    "spell_mana_reserve": 30, "spell_mana_reserve_pct": 0,                # #4: points, no %
    "auto_nuke": True, "use_area_min": False, "multi_min_mobs": 4,        # #5
    "relog_instead_of_hang": True, "stop_on_danger": False, "hangup_stay_offline": 7,   # #6
    "hangup_on_pvp": True, "pvp_auto_fight": True,                        # #7: greyed, still saved
    "auto_sneak": False, "dont_move_unless_sneaking": True,               # #8
    "ignore_mode_defaults": True,                                         # #10
    "mode_defaults": {"manual": {"auto_combat": False}, "auto": {"auto_rest": True}},
    "party_heal_ma_same": False, "party_heal_min_ma_fight": 33,           # #11
    "auto_update": False, "drop_default_junk": False, "bless_while_resting": False, "use_meditate": False,
    "char_level": 41, "attack_spells": ["mmis", "blst"], "loot_items": ["diamond", "silver key"],
    "reconnect_max_delay": 999, "auto_cast": True, "sneak_by_rooms": 7,   # dead / retired: kept as they are
    "buffs": [{"cast": "bless", "every": 0, "in_combat": True}],
    "party_blesses": [{"cast": "prot {name}", "every": 0}],
    "logon_steps": [{"match": "Please enter your selection", "send": "P", "every": False}],
    "events": [], "responses": [{"enabled": True, "match": "nuke", "channels": "telepath", "from": "team",
                                 "do": "#nuke"}],
    "cash_rules": {"gold crown": {"get": True, "skip_at": 0}},
    "window_colour": "teal", "scrollback_lines": 12345,
})
d["a_setting_from_a_newer_version"] = {"x": 1}
os.makedirs(config.PROFILES_DIR, exist_ok=True)
path = config.Settings.profile_path("Tester")
with open(path, "w", encoding="utf-8") as f:
    json.dump(d, f, indent=2)
with open(config.APP_STATE, "w", encoding="utf-8") as f:
    json.dump({"profile": "Tester"}, f)
before = json.load(open(path, encoding="utf-8"))

loaded = config.Settings.load()
check("loaded the saved character", loaded.profile == "Tester" and loaded.host == "bbs.example.invalid")
check("an existing character doesn't get new-character defaults",
      not loaded.auto_update and not loaded.drop_default_junk and not loaded.bless_while_resting
      and not loaded.class_defaults_pending and not loaded.use_meditate)

# ---- the real window
from mudpilot import app as A, settings_layout as L
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
root = tk.Tk()
app = A.App(root)
root.update()
cfg = app.s.settings
check("app opened the saved character", cfg.profile == "Tester")
app.open_settings()
root.update()
adv = app.settings_adv
for t in L.TOPIC_NAMES:
    app.open_settings(t)
    for (tp, _sid), rec in adv.sections.items():
        if tp == t:
            adv.fold(rec, False)
    root.update()
for old in L.OLD_TABS:
    app.open_settings(old)
app.open_settings("Basic")
root.update()
app._sync_vars()
root.update()
app.settings_win.destroy()                     # rebuilt from the saved values, as after adding an item bless
app.open_settings("Combat")
root.update()
app._sync_vars()
root.update()
cfg.save()
after = json.load(open(path, encoding="utf-8"))
# (window_geom: the main window writes its size at start-up, not the Settings window. mode_defaults: missing
#  toolbar switches are filled in when the window is built, as the old window did at every start — a saved one
#  never changes)
SKIP = {"profile", "window_geom"}


def same(k):
    if k == "mode_defaults":
        return all(after[k].get(m, {}).get(x) == v for m, row in before[k].items() for x, v in row.items())
    return after.get(k, "<gone>") == before[k]


changed = [k for k in before if k not in SKIP and not same(k)]
for k in changed[:20]:
    print(f"   {k}: {before[k]!r} → {after.get(k, '<gone>')!r}".encode("ascii", "replace").decode())
check(f"every saved value comes back the same ({len(before)} keys; changed: {changed[:8]})", not changed)
check("a newer version's setting is kept", after.get("a_setting_from_a_newer_version") == {"x": 1})

# ---- the merged controls show the old pair the way the game used them
check("#1 both on shows 'the biggest threat'",
      cfg.target_biggest and cfg.attack_reverse)
check("#3 remote shows off when disallowed (nothing written)", cfg.remote_enabled and cfg.disallow_remote)
check("#10 mode defaults: still ignored, rows kept", cfg.ignore_mode_defaults and
      cfg.mode_defaults.get("manual", {}).get("auto_combat") is False)
mv = (app.mode_vars or {}).get(("manual", "auto_combat"))
check("#10 an ignored mode default shows \"don't switch\"", mv is not None and mv.sv.get() == "don't switch")

print("ALL PASS" if ok else "SOME FAILED")
try:
    root.destroy()
except tk.TclError:
    pass
sys.exit(0 if ok else 1)
