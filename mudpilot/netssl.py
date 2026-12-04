"""HTTPS for MudPilot's own web calls (update check/download, problem reports, phone alerts).

(Qzyphus, 2026-12-03: "couldn't check for updates … CERTIFICATE_VERIFY_FAILED unable to get local issuer
certificate" on Windows 11. Python checks certificates against the roots it can read itself; Windows only fetches a
missing root when its own TLS asks for it, so a PC that never needed GitHub's root yet fails in Python and works
in a browser. Antivirus that looks inside web traffic does the same.)

First try plain Python, as before. If the certificate check fails, try again with the system's own check
(truststore: SChannel/CryptoAPI on Windows, Security.framework on macOS, the system bundle on Linux) — still a full
certificate check, nothing is switched off — and keep using it for the rest of the session.
"""
from __future__ import annotations

import ssl
import urllib.request

_os_ctx = None          # the system-trust context, once we've needed it
_use_os = False


def os_context():
    """An SSLContext that asks the operating system to check certificates, or None if this Python can't."""
    global _os_ctx
    if _os_ctx is None:
        try:
            from ._vendor import truststore
            _os_ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        except Exception:
            _os_ctx = False
    return _os_ctx or None


def cert_error(e) -> bool:
    inner = getattr(e, "reason", None)
    for x in (e, inner):
        if isinstance(x, ssl.SSLCertVerificationError):
            return True
    return "CERTIFICATE_VERIFY_FAILED" in str(e).upper()


def urlopen(req, timeout=30):
    global _use_os
    if _use_os:
        ctx = os_context()
        if ctx is not None:
            return urllib.request.urlopen(req, timeout=timeout, context=ctx)
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except Exception as e:
        if not cert_error(e):
            raise
        ctx = os_context()
        if ctx is None:
            raise
        r = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        _use_os = True
        return r
