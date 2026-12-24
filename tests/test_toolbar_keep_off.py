"""Dan, 12-24: "auto-listen … extra lag. I didn't see an option to turn it off and keep it off" — right-click a
toolbar switch → Keep off: both mode defaults off, so starting / stopping a loop never switches it back on."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_keepoff_"))
from mudpilot import app, config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
st.mode_defaults = {"manual": {"look_on_sound": True}, "auto": {"look_on_sound": True}}
st.look_on_sound = True
logs = []
class D: pass
d = D(); d.s = s; d.mode_vars = {}; d._vars = {}; d.add_log = logs.append
d._var = lambda k: (_ for _ in ()).throw(KeyError(k))
check("not kept off to start with", not app.App._kept_off(d, "look_on_sound"))
app.App._keep_off(d, "look_on_sound", True)
check("Keep off: switch off, both mode defaults off", st.look_on_sound is False and app.App._kept_off(d, "look_on_sound"))
check(f"…said in the log ({logs[-1:]})", logs and "kept off" in logs[-1])
s.bot._mode = None; s.bot.set_mode("auto"); s.bot.set_mode("manual")
check("starting and stopping a loop leaves it off", st.look_on_sound is False)
app.App._keep_off(d, "look_on_sound", False)
check("untick: both mode defaults back on", not app.App._kept_off(d, "look_on_sound")
      and st.mode_defaults["auto"]["look_on_sound"] is True)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
