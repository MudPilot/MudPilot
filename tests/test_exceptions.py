"""Exceptions hunt (2026-11-29): an error the main loop catches reaches the day's log (with where it happened, once a
minute per site with a count) and errors.log; a background thread's crash lands in errors.log too."""
import os, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, report
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

tmp = tempfile.mkdtemp()
config.DATA_DIR = tmp
errlog = os.path.join(tmp, "errors.log")


def boom():
    return {}["missing"]


def caught():
    try:
        boom()
    except Exception as ex:
        return ex


logged = []
ex = caught()
site = report.error_site(ex)
check(f"site names the function ({site})", "boom" in site and "test_exceptions.py:" in site)
check("first time: logged", report.loop_error(ex, logged.append, now=1000.0))
check("log line says what and where", logged[-1].startswith("Error: KeyError: 'missing'")
      and site in logged[-1])
check("first time: full traceback in errors.log", os.path.exists(errlog)
      and "Traceback" in open(errlog, encoding="utf-8").read())
check("and kept for a report", any("KeyError" in t for _, t in report.ERRORS))
for i in range(30):                                  # the loop runs 20x a second: the same error again and again
    report.loop_error(caught(), logged.append, now=1001.0 + i)
check(f"same site within a minute: not logged again ({len(logged)})", len(logged) == 1)
check("errors.log gets it once", open(errlog, encoding="utf-8").read().count("Traceback") == 1)
report.loop_error(caught(), logged.append, now=1061.0)
check("a minute later: logged with a count", len(logged) == 2 and "×31" in logged[-1])

# the real thing: Session.log writes the day's log file (not just the Log tab)
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None
s = Session(st)
lines = []
s._log_file = lines.append
report._LOOP_ERRS.clear()
report.loop_error(caught(), s.log, now=2000.0)
check("Session.log -> the log file", lines and "Error: KeyError" in lines[-1])

# a background thread's crash (Python's own hook, which the new one passes it on to, is swapped for a quiet one:
# its printed traceback made runall.py count this test as failed — suite_speed 2026-12-01)
passed_on = []
threading.excepthook = lambda args: passed_on.append(args.exc_type)
report.install_error_hooks()
t = threading.Thread(target=boom, name="tester")
t.start(); t.join()
text = open(errlog, encoding="utf-8").read()
check("thread crash in errors.log", "Traceback" in text.partition("(thread tester)")[2])
check("…and still passed on to the hook before it", passed_on == [KeyError])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
