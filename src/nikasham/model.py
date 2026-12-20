"""Shared data model: severities, pillars and the Result record."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

SEVERITIES = ("low", "medium", "high", "critical")
WEIGHT = {"low": 1, "medium": 2, "high": 3, "critical": 5}
# The classic data quality pillars, plus Stability (drift) which most teams add.
PILLARS = ("Completeness", "Uniqueness", "Validity", "Accuracy",
           "Consistency", "Timeliness", "Integrity", "Stability")
DOMAINS = ("quality", "governance", "privacy", "security")   # security: credentials and AI instructions in documents


@dataclass
class Result:
    """The outcome of one rule or policy check."""
    rule_id: str
    name: str
    domain: str                  # quality | governance | privacy
    pillar: str
    severity: str
    column: Optional[str]
    passed: bool
    total: int                   # rows (or items) considered
    failed: int
    pass_rate: float             # 0..1
    threshold: float             # required pass rate (the "mostly" value)
    message: str
    policy: Optional[str] = None     # policy pack id, e.g. "gdpr"
    reference: Optional[str] = None  # legal article / standard reference
    samples: List[Dict[str, Any]] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)

    @property
    def status(self) -> str:
        return "PASS" if self.passed else "FAIL"

    def as_row(self) -> Dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status
        d["pass_rate"] = round(self.pass_rate, 4)
        d.pop("samples"); d.pop("details")
        return d


def parse_duration(text) -> float:
    """'30m', '24h', '7d', '2w' or a number of seconds -> seconds."""
    if isinstance(text, (int, float)):
        return float(text)
    s = str(text).strip().lower()
    units = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
    if s and s[-1] in units and s[:-1].replace(".", "", 1).isdigit():
        return float(s[:-1]) * units[s[-1]]
    return float(s)
