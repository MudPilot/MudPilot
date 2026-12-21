"""Edit loop's flag rewrite is atomic (bug hunt 2026-12-20, megamud_import): loopedit.write_flags opened the loop
file for writing in place, so a full disk / crash mid-write left the loop empty or cut short (write_mp and
set_folder already went through jsonfile.write_bytes). A failed write now leaves the file as it was."""
import os, sys, tempfile, builtins
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.megamud_files import MPath, Step, write_mp, read_mp
from mudpilot import loopedit
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

d = tempfile.mkdtemp()
f = os.path.join(d, "LOOP.mp")
steps = [Step("9A801000", 0, "SE", [], (1, 1), (1, 2)), Step("9A801401", 0, "SE", [], (1, 2), (1, 3)),
         Step("9A801400", 0, "NW", [], (1, 3), (1, 2)), Step("9A801401", 0, "NW", [], (1, 2), (1, 1))]
mp = MPath("Test loop", "", "9A801000", "9A801000", start_label="Glade", steps=steps)
write_mp(mp, f)
mp = read_mp(f)
before = open(f, "rb").read()

class DiskFull(OSError):
    pass

real_open = builtins.open

class _Broken:
    def __init__(self, fh):
        self.fh = fh
    def write(self, data):
        self.fh.write(data[:10])
        raise DiskFull(28, "No space left on device")
    def __getattr__(self, k):
        return getattr(self.fh, k)
    def __enter__(self):
        return self
    def __exit__(self, *a):
        self.fh.close()
        return False

def broken_open(path, mode="r", *a, **k):
    fh = real_open(path, mode, *a, **k)
    return _Broken(fh) if ("w" in mode and str(path).lower().startswith(d.lower())) else fh

builtins.open = broken_open
try:
    try:
        loopedit.write_flags(mp, [0x40, 0, 0, 0])
        raised = False
    except OSError:
        raised = True
finally:
    builtins.open = real_open
check("the failed write is reported (OSError)", raised)
check("the loop file is unchanged after a failed write", open(f, "rb").read() == before)
check("no temp file left behind", sorted(os.listdir(d)) == ["LOOP.mp"])
try:
    n_ = len(read_mp(f).steps)
except ValueError:
    n_ = 0
check("still reads as the same loop", n_ == 4)
# a normal write still works and only that step's flags change
check("write_flags works", loopedit.write_flags(mp, [0x40, 0, 0, 0]))
mp2 = read_mp(f)
check("step 1 now No attack, others not", [s.flags for s in mp2.steps] == [0x40, 0, 0, 0])
check("CRLF kept", open(f, "rb").read().count(b"\r\n") == before.count(b"\r\n"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
