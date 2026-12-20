"""Optional charts, drawn with matplotlib.

Install with ``pip install nikasham[charts]``. Without matplotlib everything else still works.
Charts are drawn on matplotlib's Agg backend with no pyplot state, so they are safe in notebooks,
servers and CI.
"""
from __future__ import annotations

import base64
import io
import re
from typing import Dict, Iterable, List, Optional

KINDS = ("overview", "domains", "pillars", "policies", "severity", "nulls", "compare")
TITLES = {"overview": "Overview", "domains": "Score by area", "pillars": "Quality pillars", "policies": "Policy packs",
          "severity": "Failed checks by severity", "nulls": "Missing values by column", "compare": "Change since the last run"}

GOOD, WARN, BAD, MUTED = "#1f7a4d", "#b45309", "#b3261e", "#8a8f98"
_INK_PLACEHOLDER = "#010203"   # swapped for currentColor in inline SVG, so dark mode works
_SEVERITY_COLOURS = {"critical": BAD, "high": "#d9531e", "medium": WARN, "low": MUTED}

_INSTALL_HINT = "Charts need matplotlib. Install it with: pip install 'nikasham[charts]'"


def available() -> bool:
    try:
        import matplotlib  # noqa: F401
        return True
    except ImportError:
        return False


def _score_colour(v: float) -> str:
    return GOOD if v >= 90 else WARN if v >= 70 else BAD


class Chart:
    """A drawn chart. Shows itself in notebooks; ``.fig`` is the matplotlib Figure."""

    def __init__(self, kind: str, title: str, fig, ink: str):
        self.kind, self.title, self.fig, self._ink = kind, title, fig, ink

    def png(self, dpi: int = 150) -> bytes:
        buf = io.BytesIO(); self.fig.savefig(buf, format="png", dpi=dpi, facecolor=self.fig.get_facecolor(), bbox_inches="tight"); return buf.getvalue()

    def svg(self, inline: bool = False) -> str:
        """SVG text. inline=True makes text and lines follow the page colour, for embedding in HTML."""
        import matplotlib
        buf = io.StringIO()
        with matplotlib.rc_context({"svg.fonttype": "none"}):   # keep text as text so it can be read and selected
            self.fig.savefig(buf, format="svg", transparent=inline, bbox_inches="tight")
        text = buf.getvalue()
        text = text[text.index("<svg"):]
        text = re.sub(r"<metadata>.*?</metadata>", "", text, flags=re.S)   # drops matplotlib's dc/cc license links
        if inline:
            text = re.sub(re.escape(self._ink), "currentColor", text, flags=re.I)
            text = re.sub(r"<svg ", '<svg role="img" aria-label="%s" ' % self.title.replace('"', ""), text, count=1)
        return text

    def save(self, path, dpi: int = 150) -> str:
        path = str(path)
        if path.lower().endswith(".svg"):
            self.fig.savefig(path, format="svg", facecolor=self.fig.get_facecolor(), bbox_inches="tight")
        else:
            self.fig.savefig(path, dpi=dpi, facecolor=self.fig.get_facecolor(), bbox_inches="tight")
        return path

    def _repr_png_(self):
        return self.png(120)

    def _repr_html_(self):
        return "<img alt='%s' src='data:image/png;base64,%s'>" % (self.title, base64.b64encode(self.png(120)).decode())

    def __repr__(self):
        return f"Chart({self.kind!r})"


def _new_fig(w, h, ink, bg):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    fig = Figure(figsize=(w, h), dpi=100, facecolor=bg); FigureCanvasAgg(fig)
    return fig


def _style(ax, ink):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color(ink)
    ax.tick_params(colors=ink, labelsize=9); ax.xaxis.label.set_color(ink); ax.yaxis.label.set_color(ink)
    ax.title.set_color(ink)


def _hbar(ax, labels: List[str], values: List[float], colours: List[str], ink, title, xmax=100.0, fmt="{:.1f}"):
    ypos = list(range(len(labels)))[::-1]
    ax.barh(ypos, values, color=colours, height=0.62)
    ax.set_yticks(ypos); ax.set_yticklabels(labels); ax.set_xlim(0, xmax * 1.12)
    for y, v in zip(ypos, values):
        ax.text(v + xmax * 0.015, y, fmt.format(v), va="center", fontsize=9, color=ink, fontweight="bold")
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold", pad=10)
    _style(ax, ink); ax.grid(axis="x", alpha=0.15, color=ink); ax.set_axisbelow(True)


def _data(report):
    s = report.summary()
    return s, {k: v for k, v in s["by_domain"].items()}, {k: v for k, v in s["by_pillar"].items()}, {k: v for k, v in s["by_policy"].items()}


def _short(report, policy_id):
    for p in report.packs:
        if p.id == policy_id: return p.short
    return policy_id


def _draw(report, kind, ax, ink, previous=None) -> bool:
    s, dom, pil, pol = _data(report)
    if kind == "domains":
        if not dom: return False
        k = list(dom); _hbar(ax, [x.title() for x in k], [dom[x] for x in k], [_score_colour(dom[x]) for x in k], ink, TITLES[kind])
    elif kind == "pillars":
        if not pil: return False
        k = list(pil); _hbar(ax, k, [pil[x] for x in k], [_score_colour(pil[x]) for x in k], ink, TITLES[kind])
    elif kind == "policies":
        if not pol: return False
        k = list(pol); _hbar(ax, [_short(report, x) for x in k], [pol[x] for x in k], [_score_colour(pol[x]) for x in k], ink, TITLES[kind])
    elif kind == "severity":
        sev = s["failed_by_severity"]; k = [x for x in ("critical", "high", "medium", "low")]
        top = max(max(sev.values()), 1)
        _hbar(ax, [x.title() for x in k], [sev[x] for x in k], [_SEVERITY_COLOURS[x] for x in k], ink, TITLES[kind], xmax=float(top), fmt="{:.0f}")
    elif kind == "nulls":
        prof = report.profile()
        if not {"column", "null_pct"} <= set(prof.columns): return False          # a document report has no columns to profile
        prof = prof[["column", "null_pct"]]; prof = prof[prof.null_pct > 0].sort_values("null_pct", ascending=False).head(15)
        if prof.empty: return False
        v = [float(x) for x in prof.null_pct]; _hbar(ax, list(prof.column), v, [WARN if x < 20 else BAD for x in v], ink, TITLES[kind], xmax=max(max(v), 5.0), fmt="{:.1f}%")
    elif kind == "compare":
        if previous is None: return False
        a, b = previous.summary()["by_domain"], dom; k = [x for x in b if x in a]
        if not k: return False
        import numpy as np
        x = np.arange(len(k)); w = 0.36
        ax.bar(x - w / 2, [a[i] for i in k], w, color=MUTED, label="Before")
        ax.bar(x + w / 2, [b[i] for i in k], w, color=[_score_colour(b[i]) for i in k], label="Now")
        for xi, i in zip(x, k):
            ax.text(xi - w / 2, a[i] + 1, f"{a[i]:.1f}", ha="center", fontsize=9, color=ink)
            ax.text(xi + w / 2, b[i] + 1, f"{b[i]:.1f}", ha="center", fontsize=9, color=ink, fontweight="bold")
        ax.set_xticks(x); ax.set_xticklabels([i.title() for i in k]); ax.set_ylim(0, 115)
        ax.set_title(TITLES[kind], loc="left", fontsize=11, fontweight="bold", pad=10); _style(ax, ink)
        ax.legend(frameon=False, labelcolor=ink, fontsize=9, loc="upper right")
    else:
        raise ValueError(f"unknown chart {kind!r}. Choose from {', '.join(KINDS)}")
    return True


def make_chart(report, kind: str = "overview", previous=None, ink: str = "#14171C", bg: str = "#ffffff", _svg_ink: Optional[str] = None) -> Optional[Chart]:
    if not available(): raise ImportError(_INSTALL_HINT)
    if kind not in KINDS: raise ValueError(f"unknown chart {kind!r}. Choose from {', '.join(KINDS)}")
    ink_used = _svg_ink or ink
    if kind == "overview":
        s = report.summary(); fig = _new_fig(11, 7.2, ink_used, bg)
        fig.suptitle(f"{s['dataset']}: score {s['score']}/100, {s['checks_passed']}/{s['checks']} checks passed", x=0.02, ha="left", fontsize=13, fontweight="bold", color=ink_used)
        axes = [fig.add_subplot(2, 2, i + 1) for i in range(4)]
        for ax, k in zip(axes, ("domains", "pillars", "policies", "severity")):
            if not _draw(report, k, ax, ink_used): ax.axis("off"); ax.text(0, 0.5, f"{TITLES[k]}: nothing to show", color=ink_used, fontsize=10, transform=ax.transAxes)
        fig.tight_layout(rect=(0, 0, 1, 0.94), h_pad=2.2, w_pad=3)
        return Chart(kind, TITLES[kind], fig, ink_used)
    h = {"nulls": 5.0, "pillars": 3.6, "compare": 3.6}.get(kind, 3.0)
    fig = _new_fig(7.5, h, ink_used, bg); ax = fig.add_subplot(1, 1, 1)
    if not _draw(report, kind, ax, ink_used, previous): return None
    fig.tight_layout()
    return Chart(kind, TITLES[kind], fig, ink_used)


def make_charts(report, kinds: Optional[Iterable[str]] = None, previous=None, **kw) -> Dict[str, Chart]:
    out: Dict[str, Chart] = {}
    for k in (kinds or [x for x in KINDS if x != "compare" or previous is not None]):
        c = make_chart(report, k, previous=previous, **kw)
        if c is not None: out[k] = c
    return out


def inline_svgs(report) -> Dict[str, Dict[str, str]]:
    """Charts for the HTML dashboard: inline SVG whose colours follow the page theme."""
    res = {}
    for k, c in make_charts(report, [x for x in KINDS if x != "compare"], bg="none", _svg_ink=_INK_PLACEHOLDER).items():
        res[k] = {"title": c.title, "svg": c.svg(inline=True)}
    return res
