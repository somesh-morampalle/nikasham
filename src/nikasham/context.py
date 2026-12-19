"""Run context shared by every rule: data, metadata, regions and (lazy) PII detections."""
from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional

import pandas as pd

from .meta import AssetMeta


class Context:
    def __init__(self, df: pd.DataFrame, meta: AssetMeta, regions: List[str], storage_region: Optional[str],
                 references: Dict[str, pd.DataFrame], detector=None, now: Optional[dt.datetime] = None):
        self.df, self.meta, self.regions = df, meta, regions
        self.storage_region = storage_region or meta.storage_region
        self.references = references
        self.now = now or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        self._detector, self._detections = detector, None

    @property
    def detections(self):
        if self._detections is None:
            from .privacy.detect import scan
            self._detections = scan(self.df, self.meta, detector=self._detector)
        return self._detections

    @property
    def pii_columns(self) -> set:
        return {d.column for d in self.detections if d.confidence >= 0.5}

    def is_pii(self, column: Optional[str]) -> bool:
        return column in self.pii_columns if column else False

    def samples(self, df: pd.DataFrame, bad: pd.Series, column: Optional[str], limit: int = 5) -> List[Dict[str, Any]]:
        """A few failing rows. Values from personal-data columns are never shown."""
        idx = list(df.index[bad.values][:limit])
        hide = self.is_pii(column)
        out = []
        for i in idx:
            val = "[hidden: personal data]" if hide else (str(df.at[i, column])[:80] if column in df.columns else "")
            out.append({"row": i if isinstance(i, (int, str)) else str(i), "value": val})
        return out
