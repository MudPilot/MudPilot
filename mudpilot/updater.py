"""In-app update check (0.8.200, Dan: "a prompt that they're using an old version with a button to view the release
notes, then they can decide if they want to update").

At start (and Help → Check for updates) it asks GitHub for the newest MudPilot release. Nothing about the player is
sent: one plain request for the public release list, with "MudPilot/<version>" as the client name. If it's newer,
the app shows a bar: What's new / Update / Skip this version.

Update downloads the release zip next to the install, the folder the launcher already looks in, and the launcher
installs it the next time MudPilot opens (a restart under the launcher does it straight away). Only the compiled
build updates itself this way: a source install (MudPilot.bat) is told, but never sent the compiled zip.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request

from . import netssl
from . import __version__

API = "https://api.github.com/repos/MudPilot/MudPilot/releases/latest"
FROZEN = "__compiled__" in globals() or getattr(sys, "frozen", False)
LINUX = sys.platform.startswith("linux")
MAC = sys.platform == "darwin"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def vtuple(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v or "")) or (0,)


def frozen() -> bool:
    try:
        from . import launcher
        return bool(launcher.FROZEN)
    except Exception:
        return FROZEN


def mac_arch() -> str:
    """'arm64' (Apple Silicon) or 'x64' (Intel)."""
    import platform
    return "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"


def _asset_names(ver: str) -> list:
    """This system's zip names, best first. 0.8.224.2: a Mac took the Windows zip (anything not Linux was Windows) —
    the Mac build is MudPilot-x.y.z-mac-arm64.zip / -mac-x64.zip (or one -mac.zip for both)."""
    if LINUX:
        return [f"MudPilot-{ver}-linux.zip"]
    if MAC:
        return [f"MudPilot-{ver}-mac-{mac_arch()}.zip", f"MudPilot-{ver}-mac.zip"]
    return [f"MudPilot-{ver}.zip"]


def _asset_name(ver: str) -> str:
    return _asset_names(ver)[0]


LATEST = {"ver": "", "t": 0.0}       # what GitHub's latest release was the last time anything here asked


def newer() -> str:
    """The newest release seen, when it's newer than this copy ('' otherwise)."""
    v = LATEST.get("ver") or ""
    try:
        return v if v and vtuple(v) > vtuple(__version__) else ""
    except Exception:
        return ""


def check(timeout=10) -> dict | None:
    """{'version', 'url' (release page), 'notes', 'asset' (zip URL for this system or None), 'size'} when GitHub has
    a newer release than this one; None when we're up to date. Raises on network trouble."""
    req = urllib.request.Request(API, headers={"User-Agent": f"MudPilot/{__version__}",
                                               "Accept": "application/vnd.github+json"})
    with netssl.urlopen(req, timeout=timeout) as r:
        rel = json.load(r)
    ver = (rel.get("tag_name") or "").lstrip("vV")
    if ver:
        LATEST.update(ver=ver, t=time.time())       # (the phone page's "update available" badge)
    if not ver or vtuple(ver) <= vtuple(__version__):
        return None
    names = {a.get("name"): a for a in rel.get("assets") or []}
    asset = next((names[n] for n in _asset_names(ver) if n in names), None)
    return {"version": ver, "url": rel.get("html_url") or "", "notes": (rel.get("body") or "").strip(),
            "asset": asset.get("browser_download_url") if asset else None,
            "size": int(asset.get("size") or 0) if asset else 0}


def install_dir() -> str:
    """The install's top folder (MudPilot\\, with app\\ or mudpilot\\ in it) — the launcher's ROOT.
    (bug hunt 2026-11-30, a Linux player on 0.8.227.16: Update downloaded, restarted, still the old version. Compiled,
    this file is app\\<version>\\mudpilot\\updater.py, so ROOT here is app\\<version>\\ and the zip went into app\\ —
    a folder the launcher never looks in. Every compiled build, not just Linux.)"""
    try:
        from . import launcher
        return launcher.ROOT
    except Exception:
        return ROOT


def _writable(d) -> bool:
    try:
        fd, p = __import__("tempfile").mkstemp(prefix=".mp-write-", dir=d)
        os.close(fd)
        os.remove(p)
        return True
    except OSError:
        return False


def download_dir() -> str:
    """Where the launcher looks for a newer zip: the folder the install sits in (e.g. Downloads). A player's install
    in C:\\Program Files (x86)\\MudPilot (12-29): the folder above isn't ours to write in — 'Permission denied:
    MudPilot-0.8.327.zip.part' — so the install folder itself (the launcher looks there too)."""
    up = os.path.dirname(install_dir())
    return up if _writable(up) else install_dir()


def installed(ver: str) -> bool:
    """Another character sharing this install already unpacked this version into app\\ (nothing to download)."""
    try:
        from . import launcher
        return ver in launcher.app_versions(install_dir())
    except Exception:
        return False


def download_or_installed(info: dict, progress=None, wait=90):
    """download(), unless another character here already installed it — then None (the restart opens that one).
    Dan, 12-13: three characters on one PC fetched 0.8.227.110 at once; two failed 'Access is denied' on the zip the
    first one's launcher was unpacking (and then deleting), and stayed on the old version."""
    ver = info.get("version") or ""
    if ver and installed(ver):
        return None
    try:
        return download(info, progress) if progress else download(info)
    except PermissionError:
        import time as _t
        end = _t.time() + wait
        while _t.time() < end:                 # someone else is installing it right now: wait for that
            if ver and installed(ver):
                return None
            _t.sleep(3)
        raise


def download(info: dict, progress=None) -> str:
    """Fetch the release zip beside the install; returns its path. Only from GitHub's own download host."""
    url = info.get("asset") or ""
    if not url.startswith("https://github.com/MudPilot/MudPilot/releases/download/"):
        raise ValueError("not a MudPilot release download")
    dest = os.path.join(download_dir(), os.path.basename(url.split("?")[0]) or _asset_name(info["version"]))
    tmp = f"{dest}.{os.getpid()}.part"         # (two characters fetching it at once never share one .part file)
    req = urllib.request.Request(url, headers={"User-Agent": f"MudPilot/{__version__}"})
    import zipfile
    try:
        with netssl.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            got, total = 0, int(r.headers.get("Content-Length") or info.get("size") or 0)
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if progress:
                    progress(got, total)
        try:
            with zipfile.ZipFile(tmp) as z:          # a broken download never reaches the launcher
                if z.testzip() is not None or not any(n.startswith("MudPilot/") for n in z.namelist()):
                    raise ValueError("the download isn't a MudPilot zip")
        except zipfile.BadZipFile:
            raise ValueError("the download isn't a MudPilot zip")
        os.replace(tmp, dest)
    except BaseException:
        # no half-downloaded .part left beside the install (0.8.201, bug hunt)
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return dest


def explain(e: BaseException, stage: str = "download", folder: str | None = None) -> str:
    """A plain-words reason an update check / download failed, and what to do about it (Dan, 2026-12-03: Qzyphus's
    Update failed with a box that didn't tell him why). stage: 'check' or 'download'. The exception's own text goes
    on a last 'Details:' line for a report."""
    import errno
    import socket
    import ssl
    import urllib.error
    where = folder or download_dir()
    what = "check for updates" if stage == "check" else "download the update"
    msg = ""
    inner = getattr(e, "reason", None) if isinstance(e, urllib.error.URLError) else None
    if isinstance(e, urllib.error.HTTPError):
        code = e.code
        if code in (403, 429):
            msg = ("GitHub is limiting how often it can be asked right now (too many requests from your internet "
                   "connection). Wait an hour or so and try again.")
        elif code == 404:
            msg = ("GitHub doesn't have the file for your system yet. The Mac and Linux files can arrive a few minutes "
                   "after a release goes up. Try again in 10-15 minutes.")
        elif code >= 500:
            msg = "GitHub is having trouble at the moment (not your end). Try again in a few minutes."
        else:
            msg = f"GitHub refused the request (error {code}). Try again later."
    elif isinstance(e, (socket.timeout, TimeoutError)) or isinstance(inner, (socket.timeout, TimeoutError)):
        msg = ("The connection to GitHub timed out. Your internet may be slow or dropping out. Try again; if it keeps "
               "happening, a firewall or antivirus may be holding MudPilot's connection.")
    elif isinstance(inner, ssl.SSLError) or isinstance(e, ssl.SSLError) or "CERTIFICATE" in str(e).upper():
        msg = ("The secure connection to GitHub couldn't be checked. Usually that's an antivirus or firewall that looks "
               "inside web traffic, or your computer's date and time being wrong. Check the clock, or allow MudPilot "
               "in the antivirus, then try again.")
    elif isinstance(inner, socket.gaierror) or isinstance(e, socket.gaierror):
        msg = ("MudPilot couldn't find github.com. Check that this computer is online (open a web page), then try "
               "again.")
    elif isinstance(inner, (ConnectionRefusedError, ConnectionResetError, ConnectionAbortedError, PermissionError)) or \
            "10013" in str(e) or "10054" in str(e):
        msg = ("The connection to GitHub was blocked or cut off. A firewall or antivirus may be stopping MudPilot from "
               "going online: allow MudPilot.exe in it, then try again.")
    elif isinstance(e, urllib.error.URLError):
        msg = "MudPilot couldn't connect to GitHub. Check that this computer is online, then try again."
    elif isinstance(e, PermissionError) or getattr(e, "errno", None) in (errno.EACCES, errno.EPERM, errno.EROFS):
        msg = (f"MudPilot isn't allowed to save files in:\n{where}\n\nThat happens when MudPilot sits in a protected "
               "folder (like Program Files), a synced folder (OneDrive), or the zip is open in another program. Move "
               "the MudPilot folder somewhere of your own, like Downloads or Documents, or close that program, and "
               "try again.")
    elif getattr(e, "errno", None) == errno.ENOSPC:
        msg = f"The disk is full, so the update couldn't be saved in:\n{where}\n\nFree some space and try again."
    elif isinstance(e, ValueError) and "isn't a MudPilot zip" in str(e):
        msg = ("The download came through broken (it was probably cut off part way). Nothing was changed. Try "
               "Update again.")
    elif isinstance(e, ValueError) and "not a MudPilot release" in str(e):
        msg = ("This release has no download for your system. Get it from the GitHub page with What's new → Open on "
               "GitHub.")
    elif isinstance(e, OSError):
        msg = (f"Saving the update in this folder didn't work:\n{where}\n\nTry again; if it keeps failing, move the "
               "MudPilot folder to Downloads or Documents.")
    else:
        msg = "Something unexpected went wrong. Try again; if it keeps happening, send a report (Help → Report a problem)."
    detail = f"{e.__class__.__name__}: {e}".strip()
    return f"MudPilot couldn't {what}.\n\n{msg}\n\nDetails: {detail[:200]}"


def under_launcher() -> bool:
    return os.environ.get("MUDPILOT_LAUNCHER") == "1"
