"""Character → New character… / Duplicate this character… (UI bug hunt 2026-11-30): a name that's already taken — or
one with no letters or numbers, which is saved as Default.json — must not write fresh settings over that character."""
import os, sys, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
_tmp = tempfile.mkdtemp(prefix="mp_newchar_")
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(_tmp, "data")
from mudpilot import config, app as A
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

said = []
A.messagebox.showinfo = lambda *a, **k: said.append(a)
answer = {"v": None}
A.simpledialog.askstring = lambda *a, **k: answer["v"]

# an existing character with its own settings
os.makedirs(config.PROFILES_DIR, exist_ok=True)
rev = config.Settings(); rev.profile = "Revolution"; rev.username = "rev"; rev.host = "example.invalid"; rev.save()
dflt = config.Settings(); dflt.profile = "Default"; dflt.username = "dflt"; dflt.save()


class FakeApp:
    new_profile = A.App.new_profile
    def __init__(self):
        class S: pass
        self.s = S(); self.s.settings = config.Settings.load("Default"); self.root = None
        self.switched = []
    def switch_profile(self, name, save_current=True):
        self.switched.append(name)


def username_of(name):
    with open(config.Settings.profile_path(name), encoding="utf-8") as f:
        return json.load(f).get("username")


for copy in (False, True):
    for nm in ("Revolution", "revolution", " Revolution ", "???", "   "):
        fa, said[:] = FakeApp(), []
        answer["v"] = nm
        fa.new_profile(copy=copy)
        check(f"{'Duplicate' if copy else 'New'} {nm!r}: nothing switched", not fa.switched)
    check(f"{'Duplicate' if copy else 'New'}: Revolution's settings kept", username_of("Revolution") == "rev")
    check(f"{'Duplicate' if copy else 'New'}: Default's settings kept", username_of("Default") == "dflt")

fa, said[:] = FakeApp(), []
answer["v"] = "Buddy"
fa.new_profile()
check("a new name still makes the character", fa.switched == ["Buddy"] and os.path.exists(config.Settings.profile_path("Buddy")))
check("...and says nothing", not said)
check("...fresh settings (no copied login)", username_of("Buddy") in ("", None))
fa = FakeApp()
answer["v"] = "Evolution"
fa.new_profile(copy=True)
check("duplicate to a new name copies", fa.switched == ["Evolution"] and username_of("Evolution") == "dflt")
answer["v"] = None
fa = FakeApp(); fa.new_profile()
check("Cancel: nothing", not fa.switched)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
