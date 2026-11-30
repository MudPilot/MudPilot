"""Bug hunt 2026-11-29 (what a brand-new player hits): track alerts only from our own track, never a stranger's chat;
a MegaMUD .ini's password goes to the credential store, never the profile; Connect → Import from MegaMUD with no
host keeps the box open; a player's own MME import isn't swapped for the bundled map; a data folder that's gone
asks again instead of crashing the launcher. Nothing here touches the real credential store or data folders."""
import os, sys, time, shutil, sqlite3, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
stored = []
config.set_password = lambda u, pw, host="": stored.append((u, bool(pw), host)) or True   # never the real keyring
config.get_password = lambda *a, **k: None
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# ---------------------------------------------------------------- 1. track alerts
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
st.track_alert = True; st.track_alert_channel = "broadcast"
s = Session(st); s._no_log_file = True
sent = []
class FakeTel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = FakeTel(); s._want_connected = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
def heard(*lines):
    sent.clear(); feed(*lines)
    s.responses._pending_at -= 2; s.responses.tick()
    return [c for c in sent if c.startswith("br ")]
check("a stranger's gossip naming someone: no broadcast",
      not heard("Zed gossips: Smith came by here looking for you"))
check("a broadcast naming someone: no broadcast",
      not heard("Arrak broadcasts: Anyone seen Dorn? Dorn passed through town an hour ago"))
check("a loose track line with no track sent: nothing", not heard("You notice the tracks of Lexxy heading north."))
s.send("trac")
out = heard("Smith went north from here.")
check(f"after 'trac': 'went … from here' → one alert ({out})", out == ["br Tracks: Smith (north) near ?"])
s.send("track")
out = heard("You notice the tracks of Lexxy heading north.")
check(f"after 'track': the loose pattern counts ({out})", any(c.startswith("br Tracks: Lexxy") for c in out))
s.responses._track_sent_at -= 11
check("10 s later: the loose pattern doesn't", not heard("You notice the tracks of Mirage heading east."))
check("a 'went … from here' line still counts on its own", heard("Imani went south from here."))

# ---------------------------------------------------------------- 2. MegaMUD .ini password
from mudpilot.megamud_profile import plan_import, apply_import
def enc(pw):                                   # megamud_import._decode_password, backwards
    return "".join("%02X" % ((-(j * j) - ord(c)) % 256) for j, c in enumerate(pw))
rows = [("Character", "Name", "Tester"), ("Character", "UserID", "tuser"), ("Character", "Password", enc("hunter2")),
        ("Character", "Passkey", "x"), ("Settings", "ManaRest%", "40")]
maps, extra = plan_import(rows)
check(f"no key with 'pass' kept ({sorted(extra)})", not any("pass" in k.lower() for k in extra))
check("other keys still kept / mapped", "Character/Name" in extra and any(m[3] == "rest_below_ma" for m in maps))
new = config.Settings(); new.save = lambda: None
new.megamud_extra = {"Character/Password": "8B9C9DA0", "Character/Name": "Old"}
apply_import(new, maps, extra)
check(f"an old saved password is cleared from megamud_extra ({sorted(new.megamud_extra)})",
      not any("pass" in k.lower() for k in new.megamud_extra) and "Character/Name" in new.megamud_extra)
tmp = tempfile.mkdtemp(prefix="mp_newplayer_")
ini = os.path.join(tmp, "Tester.ini")
with open(ini, "w", encoding="latin-1") as f:
    f.write(f"[Character]\nName=Tester\nUserID=tuser\nPassword={enc('hunter2')}\n")
from mudpilot import app as appmod
class Dlg: path = ini
new.host, new.username = "bbs.example", ""
stored.clear()
appmod.ImportCharDialog._save_login(Dlg(), new)
check(f"profile import: password to the credential store ({stored})",
      stored == [("tuser", True, "bbs.example")] and new.username == "tuser")
stored.clear(); new.username = "someoneelse"
appmod.ImportCharDialog._save_login(Dlg(), new)
check("a different User-ID on the profile: not stored under it", not stored)

# ---------------------------------------------------------------- 3. Connect → Import from MegaMUD, no host
import tkinter as tk, tkinter.filedialog as fd
root = tk.Tk(); root.withdraw()
notes, errs, conns = [], [], []
appmod.messagebox.showinfo = lambda *a, **k: notes.append(a[1] if len(a) > 1 else "")
appmod.messagebox.showerror = lambda *a, **k: errs.append(a[1] if len(a) > 1 else "")
fd.askopenfilename = lambda *a, **k: ini
class FakeS: settings = config.Settings()
FakeS.settings.save = lambda: None
class FakeApp:
    s = FakeS()
    def _do_connect(self, *a): conns.append(a)
stored.clear()
d = appmod.ConnectDialog(root, FakeApp())
d.import_megamud()
check("empty host: no connect", not conns)
check("…the box stays open", bool(d.winfo_exists()))
check("…User-ID and (masked) password filled", d.user.get() == "tuser" and d.pw.get() == "hunter2")
check(f"…told to type the host ({notes[-1:]})", notes and "host" in notes[-1].lower())
check("…nothing stored without a host", not stored)
d.host.set("bbs.example")
d.go()
check(f"then Connect works ({[c[:3] for c in conns]})", conns and conns[-1][:3] == ("bbs.example", 23, "tuser"))
class FakeSess:
    settings = config.Settings()
    password = None
    def connect(self, h, p): raise ValueError("No host set")
FakeSess.settings.save = lambda: None
class Me:
    s = FakeSess()
    def add_log(self, m): pass
errs.clear()
try:
    appmod.App._do_connect(Me(), "", 23, "tuser", "", False)
    check(f"_do_connect: 'No host set' shown, not raised ({errs})", errs and "host" in errs[-1].lower())
except ValueError:
    check("_do_connect: 'No host set' shown, not raised", False)
root.destroy()

# ---------------------------------------------------------------- 4. bundled boards vs your own MME import
def set_meta(p, src, ver):
    con = sqlite3.connect(p)
    con.execute("UPDATE meta SET v=? WHERE k='source'", (src,))
    con.execute(f"PRAGMA user_version={ver}")
    con.commit(); con.close()
def meta(p):
    con = sqlite3.connect(p)
    try:
        return con.execute("SELECT v FROM meta WHERE k='source'").fetchone()[0], \
            con.execute("PRAGMA user_version").fetchone()[0]
    finally:
        con.close()
bundled = os.path.join(config.BUNDLED_DIR, "Stock.db")
bsrc, bver = meta(bundled)
old_boards = config.BOARDS_DIR
config.BOARDS_DIR = os.path.join(tmp, "boards")
dst = config.world_path("Stock")
os.makedirs(os.path.dirname(dst))
shutil.copy2(bundled, dst); set_meta(dst, "MyBoard-custom.mdb", bver - 1)
config.install_bundled_boards()
check(f"your own import is left alone ({meta(dst)})", meta(dst) == ("MyBoard-custom.mdb", bver - 1))
shutil.copy2(bundled, dst); set_meta(dst, bsrc, bver - 1)
config.install_bundled_boards()
check(f"an older bundled copy is still upgraded ({meta(dst)})", meta(dst) == (bsrc, bver))
config.BOARDS_DIR = old_boards

# ---------------------------------------------------------------- 5. the data folder has gone
from mudpilot import datahome
for k in ("MUDPILOT_DATA_DIR", "MUDPILOT_DATA_ROOT"):
    os.environ.pop(k, None)
os.environ["MUDPILOT_HOME_POINTER"] = os.path.join(tmp, "cfg", "datahome.json")
os.environ["MUDPILOT_DEFAULT_HOME"] = os.path.join(tmp, "home", "MudPilot")
app_dir = os.path.join(tmp, "install", "MudPilot"); os.makedirs(app_dir)
gone = os.path.join(tmp, "usb", "MudPilot"); os.makedirs(gone)
datahome.remember(app_dir, gone)
check("folder there: no question", not datahome.needs_choice(app_dir))
shutil.rmtree(gone)
check("folder gone: the first-run question again", datahome.needs_choice(app_dir))
check("…with the old folder to show", datahome.chosen_root(app_dir) == os.path.abspath(gone))

shutil.rmtree(tmp, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
