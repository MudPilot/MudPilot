"""UI bug hunt 2026-12-20 (ui2):
- New character with a saved BBS on another board (Paradigm character, new one on Omniverse → Stock): the settings
  said Stock but the old board's map, paths and Game Data stayed loaded (new_profile swapped the settings in before
  switch_profile compared the boards, so it compared the new board with itself);
- giving someone @ commands for "all my characters on this BBS" on a character with no BBS address yet (a new
  character, typed address later) saved nothing anywhere and dropped this character's own entry as well;
- Game Data left open across a board switch: Rooms searched / named the old board's rooms, and Paths → Run picked by
  row number in a list that had changed since (another path started, or IndexError);
- a Record Path / Draw going when the board changed carried on with the old board's rooms;
- Settings open while switching character: the BBS tab's logon steps, the Loot tab's cash rows and the PvP tab's
  curse rows kept showing the last character's, and one edit wrote them into the new one (its character pick gone).
Windows are kept off screen (withdrawn); passwords are never read (Credential Manager stubbed)."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_base = tempfile.mkdtemp(prefix="mp_ui2_1220_")          # (bbs-list.json lives beside the data folder: keep it ours)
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


# --- remoteperms: no BBS address yet → kept for this character (not lost)
from mudpilot import remoteperms
from mudpilot.remote import CATEGORIES
st = config.Settings()
st.host = ""
st.remote_players = {"Bob": ["query"]}
st.save = lambda *a, **k: None
remoteperms.grant(st, "Bob", list(CATEGORIES), False)
check(f"no host: 'all my characters' grant kept for this character ({remoteperms.perms(st, 'Bob')})",
      set(remoteperms.perms(st, "Bob")) == set(CATEGORIES))
remoteperms.grant(st, "Bob", [], False)
check(f"no host: taking them away works ({remoteperms.perms(st, 'Bob')}, own {st.remote_players})",
      remoteperms.perms(st, "Bob") == [] and "Bob" not in st.remote_players)
st.host = "omniversebbs.com"
remoteperms.grant(st, "Carl", ["query", "location"], False)
check(f"with a host: shared as before (shared {remoteperms.shared(st).get('Carl')}, own {st.remote_players})",
      remoteperms.shared(st).get("Carl") == ["query", "location"] and "Carl" not in st.remote_players)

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
from mudpilot import app as A, bbslist
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
app = A.App(root)
root.report_callback_exception = lambda e, v, tb: errs.append(f"{e.__name__}: {v}")
root.update()

# --- new character on a saved BBS that plays another board
try:
    app.set_board("Paradigm")
    para_path = app.s.world_path
    bbslist.save([{"name": "Omniverse", "host": "omniversebbs.com", "port": 23, "board": "Stock",
                   "logon_steps": [{"match": "Please make your selection:", "send": "M", "every": True}]}])
    e = bbslist.find("Omniverse")
    app._ask_new_character = lambda copy=False: ("Newbie", e)
    app.new_profile()
    st = app.s.settings
    check(f"the new character is on the BBS's board ({st.profile}, {st.board}, {st.host})",
          st.profile == "Newbie" and st.board == "Stock" and st.host == "omniversebbs.com")
    check(f"...and that board's map is the one loaded ({app.s.world_path})",
          os.path.normcase(app.s.world_path) == os.path.normcase(config.world_path("Stock")) and
          os.path.normcase(app.s.world_path) != os.path.normcase(para_path))
    check(f"...the window's board box says so ({app.board_var.get()})", app.board_var.get() == "Stock")
    saved = config.Settings.load("Newbie")
    check(f"...saved: board {saved.board}, following {saved.bbs_name!r}", saved.board == "Stock" and
          saved.bbs_name == "Omniverse")
    # a copy of a character keeps its board (and works as before)
    app._ask_new_character = lambda copy=False: ("Newbie2", None)
    app.new_profile(copy=True)
    check(f"a copy: {app.s.settings.profile} on {app.s.settings.board}",
          app.s.settings.profile == "Newbie2" and app.s.settings.board == "Stock" and
          os.path.normcase(app.s.world_path) == os.path.normcase(config.world_path("Stock")))
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"new character test ran ({type(ex).__name__}: {ex})", False)

# --- Players tab: '@ all on/off' on a character with no address
try:
    app.s.settings.host = ""
    app.s.settings.remote_players = {}
    from mudpilot.gamedata import GameData
    from tkinter import ttk
    gw = tk.Toplevel(root)
    gd = GameData(gw, app, "Players")
    gd.pack()
    app.s.players.get("Dora")
    gd.p_fill()
    gd.p_tree.selection_set("dora")
    messagebox.askyesno = lambda *a, **k: True
    gd.p_all_remote()
    check(f"Players → @ all on with no address: Dora has them ({remoteperms.perms(app.s.settings, 'Dora')})",
          set(remoteperms.perms(app.s.settings, "Dora")) == set(CATEGORIES))
    gw.destroy()
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"players test ran ({type(ex).__name__}: {ex})", False)

# --- Game Data left open across a board switch: Rooms searches the board you're on; Paths runs the row you picked
try:
    from mudpilot.gamedata import GameData
    from tkinter import ttk
    app.set_board("Stock")
    stock = set(app.s.world.rooms)
    app.set_board("Paradigm")
    only = next(k for k in sorted(app.s.world.rooms) if k not in stock)
    gw = tk.Toplevel(root)
    gd = GameData(gw, app, "Rooms")
    gd.pack()
    app.set_board("Stock")
    rooms_tab = gd.tabs["Rooms"]

    def kids(w):
        yield w
        for c in w.winfo_children():
            yield from kids(c)
    ent = next(c for c in kids(rooms_tab) if isinstance(c, ttk.Entry))
    tree = next(c for c in kids(rooms_tab) if isinstance(c, ttk.Treeview))
    ent.delete(0, "end")
    ent.insert(0, f"{only[0]}/{only[1]}")
    root.update()
    check(f"Game Data → Rooms after switching to Stock: Paradigm-only {only} not found ({tree.get_children()})",
          not tree.get_children())
    k1 = sorted(stock)[0]
    ent.delete(0, "end")
    ent.insert(0, f"{k1[0]}/{k1[1]}")
    root.update()
    check(f"...a Stock room is, with its Stock name ({[tree.set(i, 'Name') for i in tree.get_children()]})",
          [tree.set(i, "Name") for i in tree.get_children()] == [app.s.world.room(k1).name])

    class _MP:
        def __init__(self, title):
            self.title, self.steps, self.is_loop = title, [], True
    a_, b_ = _MP("Loop A"), _MP("Loop B")
    app.s.paths = [a_, b_]
    gd2 = GameData(gw, app, "Paths")
    ptab = gd2.tabs["Paths"]
    ptree = next(c for c in kids(ptab) if isinstance(c, ttk.Treeview))
    ptree.selection_set(ptree.get_children()[1])           # Loop B
    app.s.paths = [b_]                                      # (Loop A deleted in the Paths tab meanwhile)
    ran = []
    app.s.bot.start_path = lambda mp, loop=False, **k: ran.append(mp.title)
    app.s.bot.goto = lambda *a, **k: ran.append("goto")
    try:
        next(c for c in kids(ptab) if isinstance(c, ttk.Button) and str(c.cget("text")) == "Run as loop").invoke()
    except Exception as ex:
        ran.append(f"{type(ex).__name__}: {ex}")
    check(f"Game Data → Paths: Run starts the row picked after the list changed ({ran})", ran == ["Loop B"])
    gw.destroy()
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"game data test ran ({type(ex).__name__}: {ex})", False)

# --- a recording (Map window → Record / Draw) doesn't carry on onto another board's map
try:
    rr = app.s.routerec
    k0 = next(k for k, r in app.s.world.rooms.items() if r.exits)
    rr.start_rec("path", at=k0, draw=True)
    rr.step(next(iter(app.s.world.room(k0).exits)))
    app.set_board("Paradigm")
    check(f"switching board stops a recording ({rr.active}, {rr.rooms})", not rr.active)
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"recording test ran ({type(ex).__name__}: {ex})", False)

# --- Settings open while switching character: the logon / cash / PvP rows show (and keep) the new character's
try:
    from mudpilot import config as _c
    app.open_settings("BBS")
    root.update()
    st = app.s.settings
    st.logon_steps = [{"match": "Please select your character:", "send": "1", "every": True}]
    st.cash_rules["copper farthing"] = {"get": True, "skip_at": 5}
    st.pvp_spells = [{"cast": "aaa", "tries": 3, "rounds": 0, "enabled": True}]
    st.save()
    app.switch_profile(st.profile)                        # (the boxes show this character)
    b = _c.Settings()
    b.profile = "Bee"
    b.board = st.board
    b.logon_steps = [{"match": "Please select your character:", "send": "2", "every": True}]
    b.cash_rules = dict(b.cash_rules or {}, **{"copper farthing": {"get": False, "skip_at": 0}})
    b.pvp_spells = [{"cast": "bbb", "tries": 3, "rounds": 0, "enabled": True}]
    b.save()
    app.switch_profile("Bee")
    root.update()
    shown = [(m.get(), s_.get()) for m, s_, _e in app.logon_vars if m.get()]
    check(f"BBS tab logon boxes show Bee's steps ({shown})", shown == [("Please select your character:", "2")])
    app.logon_vars[1][0].set("Please enter your selection:")
    app.logon_vars[1][1].set("P")
    root.update()
    got = [(x["match"], x["send"]) for x in app.s.settings.logon_steps]
    check(f"...an edit keeps Bee's character pick ({got})", ("Please select your character:", "2") in got and
          ("Please select your character:", "1") not in got)
    app.cash_vars["gold crown"][1].set("3")
    root.update()
    check(f"Loot tab: Bee's copper rule kept after a cash edit ({app.s.settings.cash_rules.get('copper farthing')})",
          app.s.settings.cash_rules.get("copper farthing", {}).get("get") is False)
    check(f"PvP tab curse rows show Bee's ({[r[0].get() for r in app.pvp_vars]})",
          [r[0].get() for r in app.pvp_vars][:2] == ["bbb", ""])
except Exception as ex:
    import traceback; traceback.print_exc()
    check(f"switch character test ran ({type(ex).__name__}: {ex})", False)

check(f"no window errors ({errs[:3]})", not errs)
try:
    root.destroy()
except tk.TclError:
    pass
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
