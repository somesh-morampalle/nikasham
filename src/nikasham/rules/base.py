"""Rule base classes. A rule is a small object with a type name, parameters and evaluate()."""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import pandas as pd

from ..model import SEVERITIES, Result

REGISTRY: Dict[str, type] = {}


def register(cls):
    REGISTRY[cls.type] = cls
    return cls


class Rule:
    type = "rule"
    domain = "quality"
    pillar = "Validity"
    default_severity = "medium"

    def __init__(self, column: Optional[str] = None, *, severity: Optional[str] = None, mostly: float = 1.0,
                 name: Optional[str] = None, pillar: Optional[str] = None, **params):
        self.column = column
        self.severity = severity or self.default_severity
        if self.severity not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES}")
        if not 0 < mostly <= 1:
            raise ValueError("mostly must be between 0 and 1")
        self.mostly = float(mostly)
        self._name = name
        self.params = params
        if pillar:
            self.pillar = pillar
        self.rule_id = f"{self.type}({column})" if column else self.type

    @property
    def name(self) -> str:
        return self._name or (f"{self.type.replace('_', ' ').capitalize()} · {self.column}" if self.column
                              else self.type.replace("_", " ").capitalize())

    def evaluate(self, ctx) -> Result:  # pragma: no cover
        raise NotImplementedError

    # -- helpers --
    def _result(self, passed: bool, total: int, failed: int, message: str, samples=None, pass_rate=None,
                policy=None, reference=None, **details) -> Result:
        rate = pass_rate if pass_rate is not None else (1.0 if total == 0 else 1 - failed / total)
        return Result(self.rule_id, self.name, self.domain, self.pillar, self.severity, self.column, bool(passed),
                      int(total), int(failed), float(rate), self.mostly, message, policy, reference,
                      samples or [], details)

    def _missing(self, col: str) -> Result:
        return self._result(False, 1, 1, f"column '{col}' not found", pass_rate=0.0, error="missing column")

    def to_dict(self) -> Dict[str, Any]:
        body = {k: v for k, v in {"column": self.column, "severity": self.severity,
                                  "mostly": self.mostly if self.mostly != 1.0 else None,
                                  "name": self._name, **self.params}.items()
                if v is not None and not callable(v)}
        return {self.type: body}


class RowRule(Rule):
    """A rule that decides pass/fail for each row. Implement check()."""

    def check(self, df: pd.DataFrame, ctx) -> Tuple[pd.Series, Optional[pd.Series]]:  # pragma: no cover
        raise NotImplementedError

    def evaluate(self, ctx) -> Result:
        df = ctx.df
        if self.column and self.column not in df.columns:
            return self._missing(self.column)
        try:
            ok, considered = self.check(df, ctx)
        except KeyError as e:
            return self._missing(str(e).strip("'"))
        ok = ok.fillna(False).astype(bool)
        cons = pd.Series(True, index=df.index) if considered is None else considered.fillna(False).astype(bool)
        bad = cons & ~ok
        total, failed = int(cons.sum()), int(bad.sum())
        rate = 1.0 if total == 0 else 1 - failed / total
        passed = rate + 1e-12 >= self.mostly
        msg = (f"{failed:,} of {total:,} rows fail ({(1 - rate) * 100:.1f}%)" if failed
               else f"all {total:,} rows pass")
        return self._result(passed, total, failed, msg, ctx.samples(df, bad, self.column), pass_rate=rate)
