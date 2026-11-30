"""Bug hunt 2026-11-29 (config): settings files that are damaged, hand-edited, from a newer version, or written by two
programs at once. Synthetic profiles only (a temp data folder)."""
import json, os, sys, tempfile, shutil, threading
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
D = os.path.join(tempfile.gettempdir(), "mudpilot_test_config")
shutil.rmtree(D, ignore_errors=True)
os.environ["MUDPILOT_DATA_DIR"] = D
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

P = os.path.join(D, "profiles")
os.makedirs(os.path.join(P, "backups"), exist_ok=True)
V = config.Settings.settings_version
def put(name, text):
    with open(os.path.join(P, name + ".json"), "w", encoding="utf-8") as f:
        f.write(text if isinstance(text, str) else json.dumps(text))

# fuzz: nothing malformed may crash load()
for i, junk in enumerate(["", "\x00" * 25, "{", "[]", "null", "42", '"str"', '{"settings_version": "abc"}',
                          '{"settings_version": null, "layout_right": "x"}', '{"save": 1, "load": 2, "_profile_note": 3}',
                          '{"buffs": "bless", "triggers": null, "port": [1]}', "﻿{}", '{"a": NaN}']):
    put(f"Fuzz{i}", junk)
    try:
        s = config.Settings.load(f"Fuzz{i}")
        good = isinstance(s.triggers, list) and isinstance(s.buffs, list) and callable(s.save)
    except Exception as ex:
        good = False; print("   ", repr(junk), type(ex).__name__, ex)
    check(f"malformed file {junk[:30]!r} opens without a crash", good)

# hand-edited wrong types: fixable ones fixed, the rest keep the default
put("Hand", {"port": "2323", "rest_below_hp": "sixty", "triggers": None, "auto_combat": 1, "party_wait_mins": 2.5,
             "reconnect_delay": 30.0, "buffs": {"x": 1}, "responses": None, "username": "u", "settings_version": V})
s = config.Settings.load("Hand")
check(f"'port': '2323' -> 2323 ({s.port!r})", s.port == 2323)
check(f"'rest_below_hp': 'sixty' keeps the default ({s.rest_below_hp!r})", s.rest_below_hp == config.Settings().rest_below_hp)
check("'triggers': null keeps the logon triggers", len(s.triggers) == 2)
check(f"auto_combat 1 -> True ({s.auto_combat!r})", s.auto_combat is True)
check(f"float setting kept ({s.party_wait_mins!r}), whole float into int ({s.reconnect_delay!r})",
      s.party_wait_mins == 2.5 and s.reconnect_delay == 30 and isinstance(s.reconnect_delay, int))
check("buffs as a dict keeps the default list", s.buffs == [])
check("responses null stays None (its default)", s.responses is None)

# keys a method/class attribute could be overwritten by are ignored
put("Meth", {"save": 1, "load": 2, "CONFIG_SHARED": 3, "username": "u", "settings_version": V})
s = config.Settings.load("Meth")
check("a 'save' key doesn't replace save()", callable(s.save) and isinstance(config.Settings.CONFIG_SHARED, set))

# a newer version's settings survive this version's save (launcher rollback)
put("Newer", {"username": "u", "future_thing": {"a": 1}, "settings_version": V + 5})
s = config.Settings.load("Newer")
s.save()
d = json.load(open(config.Settings.profile_path("Newer"), encoding="utf-8"))
check("unknown key kept on save", d.get("future_thing") == {"a": 1})
check("not leaked into the config slots", "future_thing" not in s._config_values())

# damaged profile: the newest good backup opens and the damaged file is kept
with open(os.path.join(P, "backups", "Dmg-2026-11-20.json"), "w") as f:
    json.dump({"username": "old", "rest_below_hp": 61, "settings_version": V}, f)
with open(os.path.join(P, "backups", "Dmg-2026-11-28.json"), "w") as f:
    json.dump({"username": "u", "rest_below_hp": 77, "settings_version": V}, f)
with open(os.path.join(P, "backups", "Dmg-2026-11-29.json"), "w") as f:
    f.write("{trunc")
put("Dmg", '{"username": "u", "rest_bel')
config.Settings._profile_note = ""
s = config.Settings.load("Dmg")
check(f"damaged -> newest good backup ({s.rest_below_hp})", s.rest_below_hp == 77 and s.username == "u")
check(f"...says so ({config.Settings._profile_note!r})", "2026-11-28" in config.Settings._profile_note)
check("...damaged file kept", os.path.exists(config.Settings.profile_path("Dmg") + ".damaged"))

# config slots: switching to an old slot must not bring its old settings_version back (old migrations re-ran)
put("Slot", {"username": "u", "settings_version": V, "chat_show_bot": True, "attempt_bash": 3,
             "config_profiles": {"2": {"name": "grouped", "values": {"settings_version": 12, "attempt_bash": 3,
                                                                     "chat_show_bot": True}}}})
s = config.Settings.load("Slot")
s.switch_config("2")
check(f"settings_version stays current after a slot switch ({s.settings_version})", s.settings_version == V)
s.save()
s = config.Settings.load("Slot")
check(f"your own choices survive the next start (attempt_bash {s.attempt_bash}, chat_show_bot {s.chat_show_bot})",
      s.attempt_bash == 3 and s.chat_show_bot is True)

# backups: 'Rev' must not prune 'Rev-PVE' backups (or its own new one)
B = os.path.join(P, "backups")
for n in range(10):
    open(os.path.join(B, f"Rev-PVE-2026-11-{n + 10:02d}.json"), "w").write("{}")
for n in range(3):
    open(os.path.join(B, f"Rev-2026-11-{n + 10:02d}.json"), "w").write("{}")
put("Rev", {"username": "u", "settings_version": V})
config._backup(config.Settings.profile_path("Rev"))
left = os.listdir(B)
check(f"Rev's backups all kept ({sum(f.startswith('Rev-2') for f in left)})", sum(f.startswith("Rev-2") for f in left) == 4)
check("Rev-PVE's backups untouched", sum(f.startswith("Rev-PVE-") for f in left) == 10)

# two writers at once (app + another thread/process): every write lands whole, no tmp left behind
target = os.path.join(D, "race.json")
errs = []
def writer(n):
    for i in range(40):
        try:
            config._write_safely(target, json.dumps({"w": n, "i": i, "pad": "x" * 2000}))
        except Exception as ex:
            errs.append(ex)
ts = [threading.Thread(target=writer, args=(n,)) for n in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]
check(f"concurrent writes: no errors ({errs[:1]})", not errs)
check("...file is whole JSON", isinstance(json.load(open(target)), dict))
check("...no temp files left", not [f for f in os.listdir(D) if f.endswith(".tmp")])

shutil.rmtree(D, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
