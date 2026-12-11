"""(12-10) Exp. Graph: exp/hour history that outlives restarts (data\\expgraph.json), rolling and EMA trend lines,
offline time shown as a gap, capped history, and the window (Session statistics → 📈 Exp graph)."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_eg_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, expgraph as E
ok = True


def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())


def near(a, b, tol=0.02):
    return a is not None and abs(a - b) <= tol * max(abs(b), 1)


# --- rolling rates from synthetic samples: 1,000 exp a minute = 60k/hr; then an hour offline; then 2,000 a minute
T0 = 1_000_000.0
smp, cum = [], 0
for i in range(121):                      # 2 h played
    smp.append([T0 + 60 * i, cum]); cum += 1000
cum -= 1000
t_back = T0 + 120 * 60 + 3600             # an hour with no samples (MudPilot closed)
for i in range(61):
    smp.append([t_back + 60 * i, cum + 2000 * i])
s = E.Series(smp)
check("steady 1,000/min = 60k/hr", near(s.rate(T0 + 600, T0 + 3600), 60000))
check("the offline hour has no rate (gap)", s.rate(T0 + 7300, T0 + 10600) is None)
check("offline time isn't counted as play", near(s.online(T0, t_back + 3600), 3 * 3600))
check("120-min window straddling the gap only counts played time",
      near(s.rolling([t_back + 1800], 7200)[0], 30 * 1000 + 30 * 2000, 0.03))   # 1 h played in that 2 h
bk = s.buckets(T0, t_back + 3600, 30)
gaps = [r is None for _b, r in bk]
check(f"buckets: gap in the middle, rates either side ({sum(gaps)} gap buckets)",
      gaps[0] is False and gaps[-1] is False and any(gaps) and near(bk[-1][1], 120000))
check("a restart's jump in time between samples isn't a fake rate",
      near(E.Series([[0, 0], [60, 1000], [5000, 900000], [5060, 901000]]).rate(0, 5060), 60000, 0.001))

# --- EMA
s2 = E.Series([[60 * i, 1000 * i] for i in range(200)])
check("EMA of a steady rate is that rate (no pull towards 0 at the start)",
      all(near(x, 60000) for x in s2.ema([300, 3000, 11000], 1800)))
step = [[60 * i, 1000 * min(i, 100) + 3000 * max(0, i - 100)] for i in range(400)]   # 60k/hr → 180k/hr at 100 min
s3 = E.Series(step)
e = s3.ema([6000 + 1800], 1800)[0]          # one time constant after the step: ~63% of the way
check(f"EMA moves ~63% in one window ({e:,.0f})", 60000 + 0.55 * 120000 < e < 60000 + 0.72 * 120000)
check("EMA times can come in any order", s3.ema([9000, 3000], 600)[1] == s3.ema([3000], 600)[0])

# --- history: cap, age, save / load
hp = os.path.join(config.DATA_DIR, "eg-test.json")
h = E.History(hp)
now = time.time()
for i in range(E.MAX_SAMPLES + 500):
    h.add(now - (E.MAX_SAMPLES + 500 - i) * 30, i * 10)
check(f"capped at {E.MAX_SAMPLES} samples ({len(h.samples)})", len(h.samples) == E.MAX_SAMPLES)
h.add(now - 10 * 86400, 0)                      # older than what's there: ignored
check("samples only go forward in time", h.samples[-1][0] > now - 3600)
h2 = E.History(hp + "2")
h2.add(now - 9 * 86400, 5); h2.add(now - 60, 10); h2.add(now, 20)
check("samples older than 8 days dropped", len(h2.samples) == 2)
h2.view.update(hours=48, trends=["60", "5"], ema=True, thick=3)
h2.save()
check("written atomically (no .tmp left)", os.path.exists(hp + "2") and not os.path.exists(hp + "2.tmp"))
h3 = E.History(hp + "2")
check("save/load round trip: samples", [e for _t, e in h3.samples] == [10, 20] and abs(h3.samples[-1][0] - now) < 1)
check("save/load round trip: window choices", h3.view["hours"] == 48 and h3.view["trends"] == ["60", "5"]
      and h3.view["ema"] is True and h3.view["thick"] == 3)
with open(hp + "3", "w") as f:
    n0 = int(now)
    f.write('{"samples": [[%d, 5], "junk", [%d, 2], [%d, 9]], "view": {"thick": 9, "hours": 7, "trends": ["x", "30"]}}'
            % (n0 - 100, n0 - 50, n0 - 70))
h4 = E.History(hp + "3")
check(f"a damaged file loads what it can ({h4.samples}, {h4.view})",
      h4.samples == [[n0 - 100.0, 5], [n0 - 50.0, 5]] and h4.view["thick"] == 3 and h4.view["hours"] == 4 and h4.view["trends"] == ["30"])
h3.clear()
check("Clear wipes the history (and saves it)", E.History(hp + "2").samples == [])


# --- recorder: once a minute in the game, carries on over restarts and Reset session stats
class St:
    exp_gained = 0; char_class = "Mage"


class Tn:
    connected = True


class Sess:
    def __init__(self):
        self.state, self.telnet, self._entered = St(), Tn(), True


hr = E.History(os.path.join(config.DATA_DIR, "rec.json"))
r = E.Recorder(hr)
s1 = Sess()
t = now - 3000
r.tick(s1, t); s1.state.exp_gained = 500; r.tick(s1, t + 30)
check("no second sample within the minute", len(hr.samples) == 1)
r.tick(s1, t + 61)
check("a sample a minute with the exp gained", hr.samples[-1][1] == 500)
s1.telnet.connected = False; s1.state.exp_gained = 700; r.tick(s1, t + 130)
check("no samples while disconnected", len(hr.samples) == 2)
s1.telnet.connected = True; s1._entered = False; r.tick(s1, t + 200)
check("no samples at the BBS menu", len(hr.samples) == 2)
s1._entered = True; r.tick(s1, t + 260)
check("back in the game: exp in between counted once", hr.samples[-1][1] == 700)
s1.state.exp_gained = 100; r.tick(s1, t + 330)          # Reset session stats → exp_gained starts again
check("Reset session stats doesn't lose or double count", hr.samples[-1][1] == 800)
s2_ = Sess(); s2_.state.exp_gained = 50; r.tick(s2_, t + 400)  # restart: a new session at 0
check("a restart carries on from the stored total", hr.samples[-1][1] == 850)

# --- the window (a fake app; then the real Session statistics button if the app builds)
import tkinter as tk
try:
    root = tk.Tk(); root.withdraw()
except tk.TclError as ex:
    print(f"(no display: window not tested: {ex})")
    print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)


class Cfg:
    my_name, profile, char_class = "Miserable", "Default", ""
    window_geom, open_windows = {}, []
    def save(self, *a, **k): pass


class App:
    pass


app = App(); app.root = root; app.windows = {}
app.s = Sess(); app.s.settings = Cfg()
eg = E.History()
for i in range(240):                     # 4 h at 1,000 a minute with a 30-min gap
    if not 100 <= i < 130:
        eg.add(now - (240 - i) * 60, 1000 * i)
eg.save()
w = E.open_window(app)
root.update(); w.geometry("900x460"); root.update()
pane = next(c for c in w.winfo_children() if isinstance(c, E.ExpGraphPane))
check(f"title says whose it is ({w.title()})", w.title() == "Exp. Graph — Miserable (Mage)")
pane.draw()
m = pane._last_model
check("five default trend lines drawn", [k for k, *_x in m["lines"]] == ["120", "60", "30", "15", "5"])
check(f"legend value ~60k/hr ({m['lines'][0][4]})", near(m["lines"][0][4], 60000, 0.05))
check("gap shows as a gap in the area", any(r is None for _b, r in m["buckets"][:-5]))
items = pane.c.find_all()
texts = [pane.c.itemcget(i, "text") for i in items if pane.c.type(i) == "text"]
check(f"legend text '120 min: 59k/hr' ({[x for x in texts if 'min' in x][:2]})", "120 min: 59k/hr" in texts)
check("y axis in k/hr", "k/hr" in texts)
check("area polygons drawn", sum(1 for i in items if pane.c.type(i) == "polygon") >= 2)
# (12-11) hover: the legend shows the figures at the moment under the mouse, with a time stamp
W = pane.c.winfo_width()
xm = m["pad"][0] + (W - m["pad"][0] - m["pad"][1]) * 0.25
pane._on_motion(type("E", (), {"x": xm})())
idx = E.ExpGraphPane.index_at(m, xm, W)
ht = [pane.c.itemcget(i, "text") for i in pane.c.find_withtag("legend") if pane.c.type(i) == "text"]
stamp = time.strftime("%H:%M", time.localtime(m["buckets"][idx][0]))
check(f"hover legend has the time stamp {stamp} ({ht[:2]})", ht and ht[0].endswith(stamp))
check("hover legend has the exp/hr there", any(x.startswith("Exp/hr:") for x in ht))
want = f"120 min: {E.fmt_k(m['lines'][0][3][idx])}"
check(f"hover shows the 120-min figure at that time ({want})", want in ht)
check("cursor line drawn", any(pane.c.type(i) == "line" for i in pane.c.find_withtag("legend")))
pane._on_leave()
ht = [pane.c.itemcget(i, "text") for i in pane.c.find_withtag("legend") if pane.c.type(i) == "text"]
check(f"mouse off → latest figures again ({ht[:1]})", "120 min: 59k/hr" in ht)
# (12-11) narrow window: less history at a readable scale, not the whole span squashed
mn = pane.model(200, 300, now=now)
check(f"narrow window cuts the history ({(mn['t1'] - mn['t0']) / 3600:.2f}h)",
      mn["cut"] and (mn["t1"] - mn["t0"]) < 4 * 3600 * 0.5)
mw = pane.model(900, 300, now=now)
check("wide window shows it all", not mw["cut"] and abs((mw["t1"] - mw["t0"]) - 4 * 3600) < 1)
pane.v_tr["5"].set(False); pane.v_tr["12h"].set(True); pane.v_ema.set(True); pane.v_hours.set(24); pane.v_thick.set(1)
pane._changed()
saved = E.History().view
check(f"menu choices saved ({saved})", saved["hours"] == 24 and "5" not in saved["trends"] and "12h" in saved["trends"]
      and saved["ema"] and saved["thick"] == 1)
check("12h trend in the legend", any(x.startswith("12 hours:") for x in
                                     (pane.c.itemcget(i, "text") for i in pane.c.find_all() if pane.c.type(i) == "text")))
from tkinter import messagebox
messagebox.askyesno = lambda *a, **k: False
pane.clear()
check("Clear asks first (No keeps it)", len(pane.h.samples) > 100)
messagebox.askyesno = lambda *a, **k: True
pane.clear()
check("Clear → Yes wipes it", pane.h.samples == [] and E.History().samples == [])
w2 = E.open_window(app)
check("opening it again raises the same window", w2 is w)
w.destroy()

# the real app's Session statistics → 📈 Exp graph button
try:
    from mudpilot import app as A
    A.App.ask_board_first_run = lambda self: None
    A.App.check_updates = lambda self, quiet=True: None
    config.Settings.save = lambda self, *a, **k: None
    real = A.App(root); root.update()
except Exception as ex:
    real = None
    print(f"(the app didn't build here — button not tested: {ex})")
if real is not None:
    from mudpilot.windows import StatsPane
    sp = StatsPane(root, real)
    btn = [c for f in sp.winfo_children() for c in f.winfo_children()
           if isinstance(c, tk.Widget) and "Exp graph" in str(c.cget("text") if "text" in c.keys() else "")]
    check("Session statistics has the 📈 Exp graph button", len(btn) == 1)
    check("recording starts with the app", getattr(real, "_expgraph", None) is not None)
    if btn:
        btn[0].invoke(); root.update()
        win = real.windows.get("Exp graph")
        check("the button opens the graph", win is not None and win.winfo_exists())
root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
