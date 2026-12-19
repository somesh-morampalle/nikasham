"""A live view of a run: a moving bar, a running trust score and one cell per check.

Terminal and notebook only; it switches itself off in CI, in pipes and on Databricks, where output cannot be redrawn.
Turn it on or off with ``nk.run(..., live=True|False)`` or the NIKASHAM_LIVE=0|1 environment variable.
The short pause between checks (``pace``) is only there so the movement can be seen. It is capped at 1.5 seconds per run.
"""
from __future__ import annotations

import os
import sys
import time
from typing import List

_SPIN_UNICODE = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
_SPIN_ASCII = "|/-\\"


def _truthy(v):
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def mode(live=None) -> str:
    """'terminal', 'notebook' or 'off'."""
    env = os.environ.get("NIKASHAM_LIVE")
    if live is None and env is not None: live = _truthy(env)
    if live is False: return "off"
    from .report.notebook import environment
    e = environment()
    if e == "jupyter" or e == "fabric": return "notebook"
    if e in ("databricks", "snowflake"): return "off"          # cannot be redrawn in place
    forced = live is True
    if sys.stdout.isatty() and (forced or not os.environ.get("CI")): return "terminal"
    return "off"


def _score(results) -> float:
    from .report.report import _weighted
    return round((_weighted(results) or 1.0) * 100, 1) if results else 100.0


def _tone(v: float) -> str:
    return "ok" if v >= 90 else "warn" if v >= 70 else "bad"


class _Base:
    def __init__(self, name: str, total: int, pace: float):
        self.name, self.total = name, total
        self.pace = 0.0 if not total else min(pace, 1.5 / total)
        self.results: List = []; self.t0 = time.time()

    def push(self, rule, res):
        self.results.append(res); self.draw(rule)
        if self.pace: time.sleep(self.pace)

    def counts(self):
        f = [r for r in self.results if not r.passed]
        return len(self.results) - len(f), len(f), {s: sum(1 for r in f if r.severity == s) for s in ("critical", "high", "medium", "low")}


class Terminal(_Base):
    RESET, DIM, BOLD = "\x1b[0m", "\x1b[2m", "\x1b[1m"
    COL = {"ok": "\x1b[38;5;78m", "warn": "\x1b[38;5;214m", "bad": "\x1b[38;5;203m", "gold": "\x1b[38;5;178m", "grey": "\x1b[38;5;244m"}

    def __init__(self, name, total, pace):
        super().__init__(name, total, pace)
        enc = (getattr(sys.stdout, "encoding", "") or "").lower()
        self.uni = "utf" in enc; self.color = "NO_COLOR" not in os.environ
        self.spin = _SPIN_UNICODE if self.uni else _SPIN_ASCII; self.tick = 0; self.lines = 0; self.last = 0.0
        self.width = max(20, min(60, (os.get_terminal_size().columns if sys.stdout.isatty() else 80) - 4))
        sys.stdout.write("\x1b[?25l")                         # hide the cursor while drawing

    def c(self, tone, text):
        return f"{self.COL[tone]}{text}{self.RESET}" if self.color else text

    def frame(self, rule=None, done=False) -> List[str]:
        n = len(self.results); frac = n / self.total if self.total else 1
        full, ink = ("█", "░") if self.uni else ("#", "-")
        filled = int(round(frac * self.width))
        score = _score(self.results); tone = _tone(score); ok, bad, sev = self.counts()
        head = f"{self.BOLD}{self.c('gold', 'nikasham')}{self.RESET} {self.c('grey', '>')} {self.name}"
        sp = "" if done else "  " + self.c("gold", self.spin[self.tick % len(self.spin)])
        bar = self.c("gold", full * filled) + self.c("grey", ink * (self.width - filled)) + f"  {n}/{self.total}"
        sq = "■" if self.uni else "o"; dot = "·" if self.uni else "."
        cols = min(self.width, self.total) or 1
        per = -(-self.total // cols)                       # checks per cell when there are more checks than columns
        cells = ""
        for i in range(cols):
            chunk = self.results[i * per:(i + 1) * per]
            cells += self.c("grey", dot) if not chunk else self.c("ok" if all(r.passed for r in chunk) else "bad", sq)
        stats = f"{self.c('ok', str(ok) + ' passed')}   {self.c('bad' if bad else 'grey', str(bad) + ' failed')}"
        if bad: stats += self.c("grey", "   " + "  ".join(f"{k} {v}" for k, v in sev.items() if v))
        now = "" if done or rule is None else self.c("grey", "checking " + (getattr(rule, "name", None) or getattr(rule, "rule_id", "")) [:self.width])
        trust = f"trust score  {self.BOLD}{self.c(tone, f'{score:.1f}')}{self.RESET}"
        out = [head + sp, bar, cells, trust, stats, now]
        if done:
            out[-1] = self.c("grey", f"done in {time.time() - self.t0:.1f}s")
        return out

    def draw(self, rule=None, done=False):
        now = time.time()
        if not done and now - self.last < 0.03: return
        self.last = now; self.tick += 1
        lines = self.frame(rule, done)
        if self.lines: sys.stdout.write(f"\x1b[{self.lines}A")
        for ln in lines: sys.stdout.write("\x1b[2K" + ln + "\n")
        self.lines = len(lines); sys.stdout.flush()

    def finish(self):
        self.draw(None, done=True); sys.stdout.write("\x1b[?25h"); sys.stdout.flush()


class Notebook(_Base):
    CSS = ("<style>.nkl{font-family:system-ui,sans-serif;max-width:620px;padding:14px 16px;border:1px solid #e3d8cb;border-radius:14px;background:#fffaf2;color:#14202b}"
           ".nkl b{font-weight:700}.nkl .bar{height:8px;border-radius:99px;background:#efe6db;overflow:hidden;margin:10px 0}"
           ".nkl .bar i{display:block;height:100%;background:linear-gradient(90deg,#c8962e,#e0ac4a);transition:width .12s}"
           ".nkl .run i{background-size:200% 100%;animation:nks 1s linear infinite;background-image:linear-gradient(90deg,#c8962e,#f3d089,#c8962e)}"
           ".nkl .cells{display:flex;flex-wrap:wrap;gap:3px}.nkl .cells s{width:10px;height:10px;border-radius:3px;text-decoration:none;animation:nkp .25s ease-out}"
           ".nkl .score{font-size:34px;font-weight:800;line-height:1}.nkl .ok{color:#1f7a4d}.nkl .warn{color:#b45309}.nkl .bad{color:#b3261e}"
           ".nkl .row{display:flex;gap:18px;align-items:baseline;flex-wrap:wrap;font-size:13px;margin-top:8px}.nkl .grey{color:#6b6b6b}"
           "@keyframes nks{to{background-position:-200% 0}}@keyframes nkp{from{transform:scale(0)}to{transform:scale(1)}}"
           "@media (prefers-reduced-motion:reduce){.nkl *{animation:none!important;transition:none!important}}</style>")

    def __init__(self, name, total, pace):
        super().__init__(name, total, pace)
        from IPython.display import HTML, display
        self.HTML = HTML; self.handle = display(HTML(self.html()), display_id=True)

    def html(self, done=False, rule=None) -> str:
        import html as h
        n = len(self.results); pct = 100 * n / self.total if self.total else 100
        score = _score(self.results); ok, bad, sev = self.counts()
        cells = "".join(f"<s style='background:{'#1f7a4d' if r.passed else '#b3261e'}' title='{h.escape(r.name)}: {'pass' if r.passed else 'fail'}'></s>" for r in self.results)
        sevtxt = " · ".join(f"{k} {v}" for k, v in sev.items() if v)
        status = f"done in {time.time() - self.t0:.1f}s" if done else ("checking " + h.escape(getattr(rule, "name", "") or "") if rule is not None else "starting")
        return (f"{self.CSS}<div class='nkl' role='status' aria-live='polite'><div><b>nikasham</b> <span class='grey'>› {h.escape(self.name)}</span></div>"
                f"<div class='bar {'' if done else 'run'}'><i style='width:{pct:.0f}%'></i></div><div class='cells'>{cells}</div>"
                f"<div class='row'><span>trust score <span class='score {_tone(score)}'>{score:.1f}</span></span>"
                f"<span class='ok'>{ok} passed</span><span class='{'bad' if bad else 'grey'}'>{bad} failed{(' (' + sevtxt + ')') if sevtxt else ''}</span>"
                f"<span class='grey'>{n}/{self.total} · {status}</span></div></div>")

    def draw(self, rule=None, done=False):
        now = time.time()
        if not done and now - getattr(self, "last", 0) < 0.05: return
        self.last = now; self.handle.update(self.HTML(self.html(done, rule)))

    def finish(self):
        self.draw(None, done=True)


def start(live, name: str, total: int, pace: float = 0.03):
    """A live display, or None when it should stay quiet."""
    m = mode(live)
    if m == "off": return None
    try:
        return Terminal(name, total, pace) if m == "terminal" else Notebook(name, total, pace)
    except Exception:
        return None
