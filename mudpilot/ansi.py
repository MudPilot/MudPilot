"""ANSI SGR parser. Turns a raw stream into lines of (text, style) segments so the
terminal can colour them and the game parser can see plain text + colours."""
from __future__ import annotations

import re

_CSI = re.compile(r"\x1b\[([0-9;?]*)([A-Za-z])")

COLORS = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]


class Style(tuple):
    """(fg 0-7 or None, bold)"""
    __slots__ = ()

    def __new__(cls, fg=None, bold=False):
        return tuple.__new__(cls, (fg, bold))

    @property
    def fg(self):
        return self[0]

    @property
    def bold(self):
        return self[1]

    @property
    def tag(self) -> str:
        return f"c{'x' if self.fg is None else self.fg}{'b' if self.bold else ''}"


class Screen:
    """A small VT100 screen (80×25) kept alongside the line stream. Full-screen BBS pages — MajorMUD's
    train stats / character editor, ANSI menus — draw by moving the cursor around; as lines those come
    out scrambled, so while one is up the window shows this grid instead."""
    def __init__(self, cols=80, rows=25):
        self.cols, self.rows = cols, rows
        self.clear()
        self.active = False           # a page is being drawn with cursor moves
        self.seq = 0                  # bumps on every change (redraw when it moves)
        self.rev = False              # reverse video (the highlighted field)
        self._saved = (0, 0)

    def clear(self):
        self.cells = [[(" ", None, False, False) for _ in range(self.cols)] for _ in range(self.rows)]
        self.r = self.c = 0

    def put(self, text, style):
        for ch in text:
            if ch == "\n":
                if self.active and self.r == self.rows - 1:
                    # a newline on the bottom row scrolls, as on any terminal (2026-11-30, a Linux player on another
                    # board: "just displaying the last line and not scrolling" — each new line overwrote row 25).
                    # 8 of them with no cursor placing in between: plain scrolling text, the page is over
                    self._rolls = getattr(self, "_rolls", 0) + 1
                    if self._rolls >= 8:
                        self.active = False
                else:
                    self.r = min(self.rows - 1, self.r + 1)
                    if self.r < self.rows - 1 or self.active:
                        continue
                self.cells.pop(0)
                self.cells.append([(" ", None, False, False) for _ in range(self.cols)])
                continue
            if ch == "\r":
                self.c = 0
                continue
            if ch == "\x08":
                self.c = max(0, self.c - 1)
                continue
            if ch == "\x0c":
                self.clear()                  # form feed: clear screen + home (MajorBBS / Worldgroup)
                continue
            if ch < " " and ch != "\t":
                continue
            if self.c >= self.cols:
                self.c = 0
                if self.r == self.rows - 1:
                    # wrapping off the bottom row scrolls too (it piled up on row 25 — the same 2026-11-30 report)
                    self.cells.pop(0)
                    self.cells.append([(" ", None, False, False) for _ in range(self.cols)])
                self.r = min(self.rows - 1, self.r + 1)
            self.cells[self.r][self.c] = (ch, style.fg, style.bold, self.rev)
            self.c += 1
        self.seq += 1

    def csi(self, params, final):
        nums = [int(x) if x.isdigit() else 0 for x in params.split(";")] if params else []
        n = (nums[0] if nums and nums[0] else 1)
        if final in ("H", "f"):
            row = (nums[0] if len(nums) > 0 and nums[0] else 1) - 1
            col = (nums[1] if len(nums) > 1 and nums[1] else 1) - 1
            self.r, self.c = max(0, min(self.rows - 1, row)), max(0, min(self.cols - 1, col))
            if params and (row or col):
                self.active = True
                self._rolls = 0       # absolute cursor moves (row;col): a full-screen page
                # (relative moves like ESC[79D ESC[K are just the game tidying its prompt line)
        elif final == "A":
            self.r = max(0, self.r - n)
        elif final == "B":
            self.r = min(self.rows - 1, self.r + n)
        elif final == "C":
            self.c = min(self.cols - 1, self.c + n)
        elif final == "D":
            self.c = max(0, self.c - n)
        elif final == "J":
            if params in ("2", ""):
                self.clear()
        elif final == "K":
            for x in range(self.c, self.cols):
                self.cells[self.r][x] = (" ", None, False, False)
        elif final == "s":
            self._saved = (self.r, self.c)
        elif final == "u":
            self.r, self.c = self._saved
        elif final == "m":
            codes = [int(c) if c.isdigit() else 0 for c in params.split(";")] if params else [0]
            for c in codes:
                if c == 0 or c == 27:
                    self.rev = False
                elif c == 7:
                    self.rev = True
        self.seq += 1

    def text_rows(self):
        return ["".join(ch for ch, *_ in row).rstrip() for row in self.cells]


class Line(list):
    """A finished line of (text, Style) pieces. `fresh` is True when the game tidied the line first (ESC[79D ESC[K):
    Paradigm does that before every new message. A wrapped piece of a long chat line has none, which is how a
    message padded to wrap as 'Evolution telepaths: @do …' on its second line is told apart from the real thing."""
    fresh = False


class AnsiStream:
    """Feed raw text; get back completed lines [(text, Style), ...] and the current
    partial line. Also reports screen clears."""

    def __init__(self):
        self.style = Style()
        self.cur: list = []
        self._cur_fresh = False
        self._col = None              # after a lone CR: the column being written over (None = adding at the end)
        self._pending = ""
        self.clear_requested = False
        self.screen = Screen()

    def feed(self, data: str) -> list:
        data = self._pending + data
        self._pending = ""
        # keep an incomplete escape for next time
        esc = data.rfind("\x1b")
        if esc != -1 and not _CSI.match(data, esc) and len(data) - esc < 16:
            self._pending = data[esc:]
            data = data[:esc]
        lines = []
        pos = 0
        for m in _CSI.finditer(data):
            self._text(data[pos:m.start()], lines)
            self.screen.put(data[pos:m.start()].replace("\x1b", ""), self.style)
            self._csi(m.group(1), m.group(2), lines)
            self.screen.csi(m.group(1), m.group(2))
            pos = m.end()
        self._text(data[pos:], lines)
        self.screen.put(data[pos:].replace("\x1b", ""), self.style)
        return lines

    def partial_text(self) -> str:
        return "".join(t for t, _ in self.cur)

    def _text(self, s: str, lines: list):
        if not s:
            return
        if "\x0c" in s:
            # form feed = clear screen (MajorBBS / Worldgroup menus): ends the line, like ESC[2J ESC[H
            for j, bit in enumerate(s.split("\x0c")):
                if j:
                    if self.cur:
                        self._finish(lines)
                    self._col = None
                    self.clear_requested = True
                self._text(bit, lines)
            return
        s = s.replace("\r\n", "\n")
        parts = s.split("\n")
        for i, p in enumerate(parts):
            while "\r" in p:
                # a lone CR goes back to the start of the line, as on a terminal (2026-11-30: other boards wipe a pager
                # with CR, spaces, CR — the next line ran on after '(N)onstop, (Q)uit, or (C)ontinue?      ').
                # Paradigm only ever sends CR LF, so nothing changes there
                head, p = p.split("\r", 1)
                self._text_bit(head)
                self._cr()
            self._text_bit(p)
            if i < len(parts) - 1:
                self._finish(lines)

    def _cr(self):
        if not self.cur:
            return                                  # LF CR (many BBSes): already at the start
        if not "".join(t for t, _ in self.cur).strip():
            self.cur, self._col = [], None          # a wiped line (the pager's gone): nothing left of it
        else:
            self._col = 0                           # the next text overwrites from the left

    def _text_bit(self, p: str):
        if p:
            p = p.replace("\x07", "").replace("\x1b", "")
            p = "".join(ch for ch in p if ch == "\t" or ch == "\x08" or ch >= " ")   # (0.8.200: keep backspaces —
            # Stock boards hide one inside direction words, 'n' 'Q' BS 'orth'; dropped here, exits read 'nQorth')
            if p:
                if p.endswith("\x08") or "\x08" in p:
                    for ch in p:
                        if ch == "\x08":
                            self._backspace()
                        else:
                            self._append(ch)
                else:
                    self._append(p)

    def _append(self, t: str):
        if self._col is not None:
            self._overwrite(t)
            return
        if self.cur and self.cur[-1][1] == self.style:
            self.cur[-1] = (self.cur[-1][0] + t, self.style)
        else:
            self.cur.append((t, self.style))

    def _overwrite(self, t: str):
        chars = [(ch, st) for seg, st in self.cur for ch in seg]
        for ch in t:
            if self._col < len(chars):
                chars[self._col] = (ch, self.style)
            else:
                chars.append((ch, self.style))
            self._col += 1
        if self._col >= len(chars):
            self._col = None                        # past the old text: adding at the end again
        self.cur = []
        for ch, st in chars:
            if self.cur and self.cur[-1][1] == st:
                self.cur[-1] = (self.cur[-1][0] + ch, st)
            else:
                self.cur.append((ch, st))

    def _backspace(self):
        if self._col is not None:
            self._col = max(0, self._col - 1)
            return
        if self.cur:
            t, st = self.cur[-1]
            t = t[:-1]
            if t:
                self.cur[-1] = (t, st)
            else:
                self.cur.pop()

    def _csi(self, params: str, final: str, lines: list):
        if final == "m":
            fg, bold = self.style
            codes = [int(c) if c.isdigit() else 0 for c in params.split(";")] if params else [0]
            for c in codes:
                if c == 0:
                    fg, bold = None, False
                elif c == 1:
                    bold = True
                elif c == 22:
                    bold = False
                elif 30 <= c <= 37:
                    fg = c - 30
                elif 90 <= c <= 97:
                    fg, bold = c - 90, True
                elif c == 39:
                    fg = None
            self.style = Style(fg, bold)
        elif final == "J" and params in ("2", ""):
            self.clear_requested = True
        elif final in ("D", "C") and self.cur and not re.match(r"\s*\[HP=", self.partial_text()):
            # cursor left/right over the line (2026-11-30: a Worldgroup board backs over its pager with ESC[nD ESC[K
            # and the next text ran on after '(C)ontinue?'). Paradigm's ESC[79D ESC[K comes after its [HP=..]: prompt,
            # which stays as it always was (the prompt chains are read off the line)
            n = int(params) if params.isdigit() and int(params) else 1
            ln = len(self.partial_text())
            col = (ln if self._col is None else self._col) + (n if final == "C" else -n)
            self._col = max(0, col) if col < ln else None
        elif final == "K":
            if self._col is not None or (params == "2" and not re.match(r"\s*\[HP=", self.partial_text())):
                # CR / cursor-left then erase-line (a pager wiped): the line ends at the cursor
                keep = "".join(t for t, _ in self.cur)[:0 if params == "2" else (self._col or 0)]
                self.cur = [(keep, self.style)] if keep.strip() else []
                self._col = None
            self._cur_fresh = True      # erase line: nothing to remove here, but it marks a new message (Line.fresh)
        elif final in ("H", "f") and self.cur:
            # cursor home on BBS screens: break line so text doesn't run together
            self._finish(lines)

    def _finish(self, lines: list):
        ln = Line(self.cur)
        ln.fresh = self._cur_fresh
        lines.append(ln)
        self.cur = []
        self._cur_fresh = False
        self._col = None


def plain(segs) -> str:
    return "".join(t for t, _ in segs)
