"""12-19, Dan: "turn on no pairing for me on the next update". data/control/settings-set.json is put into the settings
once at the next start, saved, and renamed .done; unknown names and wrong types are left out."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
root = tempfile.mkdtemp()
config.DATA_DIR = root
config.PROFILES_DIR = os.path.join(root, "profiles")
config.APP_STATE = os.path.join(root, "app.json")
os.makedirs(os.path.join(root, "control"))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
s = config.Settings(); s.profile = "Miserable"; s.my_name = "Miserable"; s.save()
json.dump({"profile": "Miserable"}, open(config.APP_STATE, "w"))
f = os.path.join(root, "control", "settings-set.json")
json.dump({"web_no_pair": True, "no_such_thing": 5, "web_control": "yes please"}, open(f, "w"))
s2 = config.Settings.load()
check("web_no_pair set", s2.web_no_pair is True)
check("unknown setting ignored", not hasattr(s2, "no_such_thing") or "no_such_thing" not in vars(s2))
check("file used once", not os.path.exists(f) and os.path.exists(f[:-5] + ".done.json"))
s3 = config.Settings.load()
check("saved: still on at the next start", s3.web_no_pair is True)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
