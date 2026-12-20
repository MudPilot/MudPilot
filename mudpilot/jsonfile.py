"""Small JSON files that heal themselves (bug hunt 2026-12-20, robust_files).

load(): a damaged file (cut short by a crash or a power cut, zero bytes, a hand edit, the wrong kind of JSON) never
crashes the caller: it's moved aside as <name>.damaged — so the next save can't destroy what's left in it — and the
last good copy (<name>.bak, made by save(backup=True) at most once an hour) is used instead, else an empty one.
save(): written to a temp file of its own, flushed to the disk and swapped in — a crash, a power cut or a full disk
leaves the old file or the new one, never half of one; two programs saving at once can't truncate each other's."""
import json
import os
import threading
import time

BACKUP_SECS = 3600


def _read(path, want):
    for i in range(5):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            break
        except PermissionError:                 # (Windows: a virus scan / sync has it locked this instant)
            if i == 4:
                raise
            time.sleep(0.05 * (i + 1))
    if want is not None and not isinstance(d, want):
        raise ValueError(f"holds a {type(d).__name__}, not a {want.__name__}")
    return d


def load(path, want=dict, note=None):
    """The file's JSON (of type `want`), else a new empty `want`. `note(text)` hears about a damaged file."""
    try:
        return _read(path, want)
    except FileNotFoundError:
        return want() if want else None
    except OSError:
        return want() if want else None
    except ValueError as ex:                     # (UnicodeDecodeError and JSONDecodeError are ValueErrors too)
        why = ex
    try:
        os.replace(path, path + ".damaged")
    except OSError:
        pass
    try:
        d = _read(path + ".bak", want)
        try:
            # put the good copy back in place (review 12-20 b): a file read again later — goto_places.json on every
            # Goto list, by every character on the board — found no file at all and opened empty
            with open(path + ".bak", "rb") as f:
                write_bytes(path, f.read())
        except OSError:
            pass
        if note:
            note(f"{os.path.basename(path)} was damaged ({why}) — kept as .damaged, opened the last good copy")
        return d
    except (OSError, ValueError):
        if note:
            note(f"{os.path.basename(path)} was damaged ({why}) — kept as .damaged, starting it afresh")
        return want() if want else None


def write_bytes(path, data: bytes):
    """Atomic write of raw bytes (temp file of our own → flush → swap in). Raises OSError; never leaves the temp."""
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        for i in range(5):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if i == 4:
                    raise
                time.sleep(0.05 * (i + 1))
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def save(path, data, backup=False, **dump_kw):
    """json.dump(data) to path, atomically. backup=True: first keep the file that's there as <name>.bak (when it
    reads back fine and the .bak is over an hour old). Raises OSError (a full disk) — the old file stays."""
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    text = json.dumps(data, **dump_kw)
    if backup:
        bak = path + ".bak"
        try:
            old = os.path.getmtime(bak)
        except OSError:
            old = 0
        if time.time() - old > BACKUP_SECS and os.path.exists(path):
            try:
                _read(path, type(data))
                with open(path, "rb") as f:
                    write_bytes(bak, f.read())
            except (OSError, ValueError):
                pass
    write_bytes(path, text.encode("utf-8"))
