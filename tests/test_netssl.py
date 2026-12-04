"""Qzyphus, 2026-12-03: update check failed with CERTIFICATE_VERIFY_FAILED (unable to get local issuer certificate).
netssl.urlopen retries a failed certificate check with the operating system's own check (vendored truststore),
and keeps using it; other errors aren't retried."""
import os, ssl, sys, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import netssl
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

check("truststore loads (an OS-checked context)", netssl.os_context() is not None)
ctx = netssl.os_context()
check("still verifies certificates", ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname)

real = urllib.request.urlopen
calls = []
def fake(req, timeout=None, context=None):
    calls.append(context)
    if context is None:
        raise urllib.error.URLError(ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate "
                                                                 "verify failed: unable to get local issuer certificate"))
    return "opened"
urllib.request.urlopen = fake
try:
    netssl._use_os = False
    r = netssl.urlopen("https://api.github.com/", timeout=5)
    check(f"cert failure → retried with the OS check ({r}, {len(calls)} tries)", r == "opened" and calls[-1] is ctx)
    calls.clear()
    netssl.urlopen("https://api.github.com/", timeout=5)
    check("then the OS check straight away", calls == [ctx])

    netssl._use_os = False
    calls.clear()
    def down(req, timeout=None, context=None):
        calls.append(context)
        raise urllib.error.URLError(OSError(11001, "getaddrinfo failed"))
    urllib.request.urlopen = down
    try:
        netssl.urlopen("https://api.github.com/", timeout=5)
        check("no network: raised", False)
    except urllib.error.URLError:
        check("no network: raised, not retried", calls == [None])
finally:
    urllib.request.urlopen = real
    netssl._use_os = False

# the real thing, when there's a network: GitHub through the OS check
try:
    with real(urllib.request.Request("https://api.github.com/repos/MudPilot/MudPilot/releases/latest",
                                     headers={"User-Agent": "MudPilot-test"}), timeout=10, context=ctx) as r:
        check(f"GitHub via the OS check: {r.status}", r.status == 200)
except urllib.error.HTTPError as e:
    check(f"GitHub via the OS check answered ({e.code})", True)
except OSError as e:
    print(f"SKIP live GitHub check (no network: {e})")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
