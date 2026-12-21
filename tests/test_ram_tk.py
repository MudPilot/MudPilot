"""RAM 12-20 (Tk side): the back-scroll kept for restarts holds each line as (text, tag) tuples with interned tags, and
Back-scroll / find copies the screen a few hundred lines at a time (one dump of the whole 20,000-line screen left the
window ~60 MB bigger for good). Same text, same colours, same saved file."""
import os, sys, tempfile, random, tracemalloc, gc, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_ramtk_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

from mudpilot import backscroll as B
from mudpilot.ansi import AnsiStream
rnd = random.Random(7)
COL = ["\x1b[0;32m", "\x1b[1;36m", "\x1b[0;37m", "\x1b[1;33m", "\x1b[0;35m"]
W = "the goblin hits you for damage Also here: orc kobold Obvious exits: north south".split()
a = AnsiStream(); L = []
for i in range(3000):
    s = "".join(rnd.choice(COL) + " ".join(rnd.choice(W) for _ in range(rnd.randint(2, 6))) + " "
                for _ in range(rnd.randint(1, 4)))
    L += a.feed(s + "\x1b[0m\r\n")

# --- back-scroll lines: compact, same content, same file
b = B.BackScroll(lambda: ["hunter2"]); b.save = lambda: None
gc.collect(); tracemalloc.start()
for segs in L:
    b.add(segs, 2500)
gc.collect(); new_mb = tracemalloc.get_traced_memory()[0] / 2**20; tracemalloc.stop()
old = []
gc.collect(); tracemalloc.start()
for segs in L:
    old.append([[t, st.tag] for t, st in segs if t])
    if len(old) > 2500 + 500:
        del old[:len(old) - 2500]
gc.collect(); old_mb = tracemalloc.get_traced_memory()[0] / 2**20; tracemalloc.stop()
check(f"same lines kept ({len(b.lines)} vs {len(old)})", [[list(s) for s in ln] for ln in b.lines] == old)
check(f"compact: {new_mb:.2f} MB vs the old lists' {old_mb:.2f} MB (at most 70%)", new_mb <= old_mb * 0.7)
check("tags are shared strings", all(sys.intern(g) is g for ln in b.lines for _t, g in ln))
b.dirty = True
B.BackScroll.save(b)
t, back = B.BackScroll.load()
check("the saved file is the same [[text, tag], ...] lists", back == old[-len(back):] and len(back) == 2500)
check("loaded lines pack to the in-memory form", B.BackScroll.pack(back) == b.lines[-2500:])
check("pack skips a malformed piece", B.BackScroll.pack([[["a", "cx"], "junk", ["b"]]]) == [(("a", "cx"),)])

# --- chunked copy of a Text = the old whole dump
import tkinter as tk
from mudpilot.app import copy_text_tags
root = tk.Tk(); root.withdraw()
src = tk.Text(root)
for segs in L[:1200]:
    for t_, st in segs:
        src.insert("end-1c", t_, (st.tag,))
    src.insert("end-1c", "\n")
# tags that run over line ends and chunk edges (a banner, a long hit)
src.insert("end-1c", "\nBANNER line\nsecond\n", ("banner_down",))
src.tag_add("long", "5.2", "37.1")
src.tag_add("long", "40.0", "41.0")
src.tag_add("edge", "14.0", "15.0")
src.tag_add("edge", "21.0", "29.0")

def old_copy(s, d):
    for key, val, idx in s.dump("1.0", "end-1c", text=True, tag=True):
        if key == "tagon":
            d.mark_set(f"on_{val}", "end-1c"); d.mark_gravity(f"on_{val}", "left")
        elif key == "tagoff":
            try:
                d.tag_add(val, f"on_{val}", "end-1c")
            except tk.TclError:
                pass
        elif key == "text":
            d.insert("end-1c", val)

d_old, d_new, d_7 = tk.Text(root), tk.Text(root), tk.Text(root)
old_copy(src, d_old)
copy_text_tags(src, d_new)
copy_text_tags(src, d_7, chunk=7)
def snap(t):
    return t.get("1.0", "end"), {g: tuple(str(x) for x in t.tag_ranges(g)) for g in t.tag_names() if g != "sel"}
check("same text and tag ranges as one whole dump", snap(d_new) == snap(d_old))
check("same with 7-line chunks (tags over chunk edges)", snap(d_7) == snap(d_old))
check("tags really were copied", len(snap(d_old)[1]) >= 5 and snap(d_old)[1]["long"])

# the Python side of the copy stays small however long the screen is
for segs in L[1200:]:
    for t_, st in segs:
        src.insert("end-1c", t_, (st.tag,))
    src.insert("end-1c", "\n")
def peak(fn):
    d = tk.Text(root); gc.collect(); tracemalloc.start()
    fn(src, d)
    p = tracemalloc.get_traced_memory()[1] / 2**20; tracemalloc.stop(); d.destroy(); return p
p_old, p_new = peak(old_copy), peak(copy_text_tags)
check(f"copy peak {p_new:.2f} MB vs whole dump {p_old:.2f} MB (at most a third)", p_new <= p_old / 3)
print("ALL PASS" if ok else "SOME FAILED", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
