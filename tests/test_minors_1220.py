"""Minor bugs other 12-20 hunts left (minors hunt, wave 5):
- Settings → BBS: an edit in the 6 logon boxes dropped every logon step past the sixth (data loss);
- Settings → Loot: the bank dropdown and the 'then loop' list (and General's start loop) kept the first board's
  banks / loops after a board switch;
- Best spots: 'Search again' clicked twice ran two searches at once;
- a players.json entry with no "name" (hand edit) broke the Players list;
- a hand-typed 'eq' logged / kept the typed word's best guess ("You put on the platinum pieces") instead of what the
  game put on ("You are now wearing X"), and logged it even when the game refused the item.
Windows are kept off screen (withdrawn); passwords are never read (Credential Manager stubbed)."""
import os, sys, tempfile, time, json, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_base = tempfile.mkdtemp(prefix="mp_minors_1220_")
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(_base, "data")
os.makedirs(os.environ["MUDPILOT_DATA_DIR"])
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
config.get_password = lambda *a, **k: None
config.set_password = lambda *a, **k: True
ok = True


def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())


here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- hand-typed 'eq': the game's item goes in the keep list, a refusal keeps / logs nothing
try:
    from mudpilot.session import Session
    st = config.Settings(); st.save = lambda *a, **k: None; st.save_quietly = lambda *a, **k: None
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True

    class T:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): pass
        def close(self): self.connected = False
    s.telnet = T()
    logs = []
    s.log = lambda m, *a, **k: logs.append(m)
    b, g = s.bot, s.state
    b.send = lambda c, **k: None
    g.carrying = ("53 platinum pieces, golden headdress (Head), rift staff (Weapon Hand), platinum plate gauntlets, "
                  "platinum boots, white gold ring")
    s.send("eq p")
    check(f"'eq p' typed: held at once (a swap straight after leaves it) ({b.manual_kept()})", b.manual_kept())
    check(f"...nothing logged before the game answers ({[l for l in logs if 'put on' in l]})",
          not [l for l in logs if "You put on" in l])
    b.note_line("You are now wearing platinum boots.")
    check(f"...the game's item is kept, not the guess ({b.manual_kept()})", b.manual_kept() == {"platinum boots"})
    put = [l for l in logs if "You put on" in l]
    check(f"...and logged by the game's name ({put})", len(put) == 1 and "platinum boots" in put[0])
    logs.clear()
    s.send("eq white gold ring")
    b.note_line("You may not wear that item!")
    check(f"refused: not kept ({b.manual_kept()})", "white gold ring" not in b.manual_kept() and
          "platinum boots" in b.manual_kept())
    check(f"...and not logged as on ({logs})", not [l for l in logs if "You put on" in l])
    # an earlier hold of the same item survives a refused second 'eq'
    s.send("eq boots")
    b.note_line("You do not have platinum boots left unequipped.")
    check(f"a refused 'eq' of something you put on earlier keeps that hold ({b.manual_kept()})",
          "platinum boots" in b.manual_kept())
    # one of MudPilot's own swaps answering in between doesn't take the place of yours
    s.send("eq gauntlets")
    b.note_line("You are now wearing golden headdress.")
    b.note_line("You are now wearing platinum plate gauntlets.")
    check(f"own swap's line in between ignored ({sorted(b.manual_kept())})",
          "golden headdress" not in b.manual_kept() and "platinum plate gauntlets" in b.manual_kept())
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"typed eq test ran ({type(ex).__name__}: {ex})", False)

import tkinter as tk
from tkinter import messagebox
try:
    root = tk.Tk(); root.withdraw()
except tk.TclError:
    print("ALL PASS (no display)" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
_ti = tk.Toplevel.__init__


def _hidden(self, *a, **k):                    # (nothing pops up on the desktop while this runs)
    _ti(self, *a, **k)
    tk.Wm.wm_withdraw(self)


tk.Toplevel.__init__ = _hidden
tk.Wm.deiconify = tk.Wm.wm_deiconify = lambda self: None
for n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, n, lambda *a, **k: None)
errs = []
from mudpilot import app as A
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
app = A.App(root)
root.report_callback_exception = lambda e, v, tb: errs.append(f"{e.__name__}: {v}")
root.update()

# --- players.json entry with no name
try:
    pl = app.s.players
    os.makedirs(os.path.dirname(pl.path), exist_ok=True)
    with open(pl.path, "w", encoding="utf-8") as f:
        json.dump({"bob": {"relationship": "Friend"}, "carl": {"name": "Carl"}, "": {"notes": "x"},
                   "dan": {"name": None}}, f)
    pl.load()
    names = [p["name"] for p in pl.rows()]
    check(f"players.json entries without a name still list ({names})", names == ["Bob", "Carl", "Dan"])
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"players test ran ({type(ex).__name__}: {ex})", False)

# --- BBS tab: logon steps past the 6 boxes survive an edit
try:
    st = app.s.settings
    steps = [{"match": f"Prompt {i}:", "send": str(i), "every": bool(i % 2)} for i in range(1, 9)]
    st.logon_steps = [dict(x) for x in steps]
    app.open_settings("BBS")
    app._logon_refresh()                         # (the boxes show the saved steps, as when the window is built)
    root.update()
    check(f"control: boxes show the first six ({[m.get() for m, _s, _e in app.logon_vars]})",
          [m.get() for m, _s, _e in app.logon_vars] == [f"Prompt {i}:" for i in range(1, 7)])
    app.logon_vars[0][1].set("one")
    root.update()
    got = [(x["match"], x["send"]) for x in app.s.settings.logon_steps]
    want = [("Prompt 1:", "one")] + [(f"Prompt {i}:", str(i)) for i in range(2, 9)]
    check(f"an edit keeps steps 7 and 8 ({got[5:]})", got == want)
    app.logon_vars[2][0].set("")                 # clear box 3 (two edits in a row: no shuffle-loss)
    app.logon_vars[3][1].set("four")
    root.update()
    got = [(x["match"], x["send"]) for x in app.s.settings.logon_steps]
    check(f"...clearing a box then another edit: 7 and 8 still there, once ({got})",
          got.count(("Prompt 7:", "7")) == 1 and got.count(("Prompt 8:", "8")) == 1 and len(got) == 7)
    check(f"...the note says so ({app.logon_more.cget('text')!r})", "2 more" in str(app.logon_more.cget("text")))
    # (player report 12-25: cleared the six boxes, couldn't reach the rest) — they move up into the emptied boxes
    root.focus_set()
    app._logon_pack()
    root.update()
    shown = [m.get() for m, _s, _e in app.logon_vars]
    check(f"...after the pause the hidden ones move up into the boxes ({shown})",
          "Prompt 7:" in shown and "1 more" in str(app.logon_more.cget("text")))
    st.logon_steps = [dict(x) for x in steps[:2]]
    app._logon_refresh()
    app.logon_vars[0][1].set("uno")
    root.update()
    got = [(x["match"], x["send"]) for x in app.s.settings.logon_steps]
    check(f"after a refresh to 2 steps, no old extras come back ({got})", got == [("Prompt 1:", "uno"), ("Prompt 2:", "2")])
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"logon steps test ran ({type(ex).__name__}: {ex})", False)

# --- Loot tab bank dropdown / loop lists after a board switch
try:
    app.set_board("Stock")
    app.open_settings("Loot")
    root.update()

    class _MP:
        def __init__(self, title):
            self.title, self.steps, self.is_loop = title, [], True
            self.start_group, self.start_label, self.folder, self.file = "", "", "", ""

        def __getattr__(self, k):
            return None
    app.s.paths = list(app.s.paths) + [_MP("Old Board Loop")]
    app._paths_changed()
    check(f"control: the Loot tab's 'then loop' has the loop ({app.dig_loop_box.cget('values')})",
          "Old Board Loop" in app.dig_loop_box.cget("values"))
    app.set_board("Paradigm")
    root.update()
    vals = list(app._bank_box[0].cget("values"))
    want = [app.NEAREST_BANK] + [l for l, _r in app.s.trips.bank_choices()]
    check(f"bank dropdown has the new board's banks ({len(vals)} vs {len(want)})", vals == want and len(want) > 1)
    check(f"'then loop' lost the old board's loop ({app.dig_loop_box.cget('values')})",
          "Old Board Loop" not in app.dig_loop_box.cget("values"))
    check(f"General's start loop too ({app.task_loop.cget('values')})",
          "Old Board Loop" not in app.task_loop.cget("values"))
    # picking a bank by name stores its room on the board loaded now
    lbl, room = app.s.trips.bank_choices()[0]
    app._bank_box[1].set(lbl)
    app._bank_box[0].event_generate("<<ComboboxSelected>>")
    root.update()
    check(f"picking {lbl!r} saves {room} ({app.s.settings.bank_room!r})",
          app.s.settings.bank_room == f"{room[0]}/{room[1]}")
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"loot lists test ran ({type(ex).__name__}: {ex})", False)

# --- Best spots: 'Search again' twice = one search
try:
    sf = app.s.spots
    gate, calls = threading.Event(), []

    def fake_find(progress=None, **k):
        calls.append(1)
        gate.wait(10)
        return {"spots": [], "reach": 0, "lairs": 0, "calibrated_on": 0, "factor": 1}
    sf.find = fake_find
    sf.kept = lambda: None
    app.spots_dialog()
    d = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel) and "Best spots" in w.title()][-1]
    t0 = time.time()
    while not calls and time.time() - t0 < 5:
        root.update(); time.sleep(0.02)

    def kids(w):
        yield w
        for c in w.winfo_children():
            yield from kids(c)
    from tkinter import ttk
    again = next(c for c in kids(d) if isinstance(c, ttk.Button) and str(c.cget("text")) == "Search again")
    again.invoke(); again.invoke()
    time.sleep(0.3); root.update()
    check(f"Search again while searching: still one search ({len(calls)})", len(calls) == 1)
    gate.set()
    t0 = time.time()
    while time.time() - t0 < 2:
        root.update(); time.sleep(0.05)
    gate.clear()
    again.invoke()
    time.sleep(0.3); root.update()
    check(f"...after it finished, Search again searches again ({len(calls)})", len(calls) == 2)
    gate.set()
    t0 = time.time()
    while time.time() - t0 < 1:
        root.update(); time.sleep(0.05)
    d.destroy()
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"best spots test ran ({type(ex).__name__}: {ex})", False)

check(f"no window errors ({errs[:3]})", not errs)
try:
    root.destroy()
except tk.TclError:
    pass
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
