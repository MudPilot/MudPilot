"""0.8.227.26 plain-words update errors (Dan, 2026-12-03: "make the error boxes more human readable... should be
pretty clear why it wouldn't update" - Qzyphus's Update box didn't say why)."""
import errno, os, socket, ssl, sys, urllib.error
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import updater
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def why(e, stage="download"):
    return updater.explain(e, stage, folder=r"C:\Users\qz\Downloads")

def http(code):
    return urllib.error.HTTPError("https://x", code, "x", {}, None)

cases = [
    ("rate limit 403", http(403), "limiting"),
    ("rate limit 429", http(429), "limiting"),
    ("no file yet 404", http(404), "doesn't have the file for your system yet"),
    ("GitHub down 503", http(503), "GitHub is having trouble"),
    ("timeout", urllib.error.URLError(socket.timeout("timed out")), "timed out"),
    ("plain TimeoutError", TimeoutError("timed out"), "timed out"),
    ("certificate", urllib.error.URLError(ssl.SSLError("CERTIFICATE_VERIFY_FAILED")), "antivirus"),
    ("no DNS", urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")), "couldn't find github.com"),
    ("firewall 10013", urllib.error.URLError(OSError("[WinError 10013] An attempt was made to access a socket")),
     "firewall"),
    ("refused", urllib.error.URLError(ConnectionRefusedError("refused")), "blocked or cut off"),
    ("other URLError", urllib.error.URLError("weird"), "couldn't connect to GitHub"),
    ("can't write the folder", PermissionError(errno.EACCES, "Access is denied"), "isn't allowed to save files"),
    ("disk full", OSError(errno.ENOSPC, "No space left on device"), "disk is full"),
    ("broken zip", ValueError("the download isn't a MudPilot zip"), "came through broken"),
    ("other OSError", OSError(errno.EIO, "I/O error"), "Saving the update"),
    ("anything else", RuntimeError("boom"), "unexpected"),
]
for name, e, want in cases:
    w = why(e)
    check(f"{name}: '{want}'", want in w and w.startswith("MudPilot couldn't download the update.") and "Details: " in w)
check("folder named when it can't save", r"C:\Users\qz\Downloads" in why(PermissionError(errno.EACCES, "denied")))
check("check stage wording", why(http(503), "check").startswith("MudPilot couldn't check for updates."))
check("details keep the raw error for reports", "HTTPError" in why(http(404)))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
