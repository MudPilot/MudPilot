"""Bug hunt 2026-12-06 (settings_ui): config slots (Alt+1..4) kept the BBS login and what MudPilot learned per slot, so
switching to a slot made earlier brought back no logon steps / quest flags / pvp_realm; the Manual/Auto mode default
boxes didn't follow a slot switch; app.json naming no profile ('null', a number) crashed start-up; a huge number typed
in a Simulate box was a Tk traceback. Synthetic data only (a temp data folder)."""
import json, os, sys, tempfile, shutil
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
D = os.path.join(tempfile.gettempdir(), "mudpilot_test_settings_ui")
shutil.rmtree(D, ignore_errors=True)
os.environ["MUDPILOT_DATA_DIR"] = D
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())

# --- config slots: login + learned data follow the character, not the slot
s = config.Settings()
s.switch_config("2"); s.switch_config("1")          # slot 2 made earlier (a copy of slot 1 back then)
learned = {"logon_steps": [{"match": "Please enter your selection:", "send": "P", "every": False}],
           "user_prompt": "Name:", "pass_prompt": "Pw:", "hide_password": True, "enter_realm_prompt": "[MM]:",
           "enter_realm_cmd": "M", "known_abils": {"145": "40"}, "smart_rest_rates": {"rest_hp": 1.5},
           "swap_owed": ["wear ring"], "last_worn": ["cloak"], "party_say_cmds": ["climb rope"],
           "cleanup_time": "04:00", "route_token_dest": {"token": "1/2"}, "pvp_realm": True, "talk_slow": 1,
           "mpsync_peers": {"Rev": {"lvl": 50}}, "last_room": "1/2", "last_loop": "Tide.mp",
           "party_stash_room": "3/606"}
for k, v in learned.items():
    setattr(s, k, json.loads(json.dumps(v)))
s.rest_below_hp = 33                                 # a real per-slot option
s.switch_config("2")
for k, v in learned.items():
    check(f"after Alt+2 {k} is still {v!r} ({getattr(s, k)!r})", getattr(s, k) == v)
check(f"...while a slot option still switches (rest_below_hp {s.rest_below_hp})", s.rest_below_hp != 33)
s.switch_config("1")
check("back on slot 1: its option is back", s.rest_below_hp == 33)
check("none of these are in a slot's saved values", not set(learned) & set(s._config_values()))

# --- app.json that names no profile: start-up opens a profile instead of crashing
os.makedirs(config.PROFILES_DIR, exist_ok=True)
good = config.Settings(); good.profile = "Hero"; good.username = "hero"; good.save()
for junk in ('{"profile": null}', '{"profile": 5}', '[]', '{"profile": ""}', '{"profile": ["x"]}'):
    with open(config.APP_STATE, "w", encoding="utf-8") as f:
        f.write(junk)
    try:
        t = config.Settings.load()
        check(f"app.json {junk} -> opens '{t.profile}'", t.profile == "Hero")
    except Exception as ex:
        check(f"app.json {junk} -> no crash ({type(ex).__name__}: {ex})", False)

# --- an old file (before the migrations) with hand-edited junk: opens, and the migrations run once
for junk in ({"layout_right": [1]}, {"layout_right": "abc"}, {"command_splitter": 5}, {"buffs": ["flux"]},
             {"buffs": [{"cast": 5}, {"cast": "flux"}]}):
    with open(config.Settings.profile_path("Old"), "w", encoding="utf-8") as f:
        json.dump(dict(junk, username="old", settings_version=0), f)
    try:
        t = config.Settings.load("Old")
        check(f"old file {junk} opens, migrated once (version {t.settings_version})",
              t.settings_version == config.Settings.settings_version)
    except Exception as ex:
        check(f"old file {junk} opens ({type(ex).__name__}: {ex})", False)
with open(config.Settings.profile_path("Old"), "w", encoding="utf-8") as f:
    json.dump({"username": "old", "settings_version": 0, "layout_right": 0.2, "buffs": [{"cast": "flux"}]}, f)
t = config.Settings.load("Old")
check(f"a squeezed layout_right is still fixed ({t.layout_right})", t.layout_right == 0.4)
check(f"an old flux buff still gets while_resting ({t.buffs})", t.buffs[0].get("while_resting") is True)

# --- Tk: the mode default boxes follow a slot switch; Simulate boxes take anything typed
import tkinter as tk
from mudpilot import app as A
root = tk.Tk(); root.withdraw()
a = A.App.__new__(A.App)
a.root = root
class S:
    pass
a.s = S()
st = config.Settings(); st.save = lambda: None
a.s.settings = st
a._vars, a._save_after = {}, None
a.refresh_buffs = a.refresh_remote = lambda: None
st.mode_defaults = {"auto": {"auto_rest": True}}
v = tk.BooleanVar(value=True)
v.trace_add("write", lambda *x: a._set_mode_default("auto", "auto_rest", v))
a.mode_vars = {("auto", "auto_rest"): v}
st.mode_defaults = {"auto": {"auto_rest": False}}      # what a slot switch puts in
a._sync_vars()
check(f"mode default box follows the slot ({v.get()})", v.get() is False)
check("...and the setting stays the slot's", st.mode_defaults["auto"]["auto_rest"] is False)

from mudpilot import simulate
W = simulate._window_cls()
w = W.__new__(W)
w.v = {"spell": tk.StringVar(value=""), "hp": tk.StringVar(value="1e999"), "level": tk.StringVar(value="inf"),
       "mobs": tk.StringVar(value="x"), "party": tk.StringVar(value="2.7")}
w.d = {"hp": 300, "level": 50, "mobs": 0, "party": 1}
try:
    o = w._opts()
    check(f"Simulate: '1e999' / 'inf' / 'x' typed -> the usual values ({o})",
          o["hp"] == 300 and o["level"] == 50 and o["mobs"] == 0 and o["party"] == 2)
except Exception as ex:
    check(f"Simulate: odd numbers typed don't raise ({type(ex).__name__})", False)
root.destroy()
shutil.rmtree(D, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
