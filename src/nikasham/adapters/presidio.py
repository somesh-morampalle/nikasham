"""Microsoft Presidio: use its NLP-based recognisers to find personal data (names, places...) in free text columns."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import List, Optional

import pandas as pd
from pandas.api import types as pdt

from ..privacy.detect import ENTITIES, Detection

_MAP = {"EMAIL_ADDRESS": "EMAIL", "PHONE_NUMBER": "PHONE", "CREDIT_CARD": "CREDIT_CARD", "IBAN_CODE": "IBAN", "US_SSN": "US_SSN",
        "IP_ADDRESS": "IP_ADDRESS", "PERSON": "PERSON_NAME", "LOCATION": "ADDRESS", "US_PASSPORT": "PASSPORT", "UK_NHS": "HEALTH_DATA",
        "IN_AADHAAR": "IN_AADHAAR", "IN_PAN": "IN_PAN", "NRP": "SPECIAL_CATEGORY", "US_DRIVER_LICENSE": "DRIVING_LICENSE",
        "MEDICAL_LICENSE": "HEALTH_DATA", "UK_NINO": "UK_NINO"}


class PresidioDetector:
    """``nikasham.run(df, ..., detector=PresidioDetector())``. Needs ``pip install nikasham[presidio]`` and a spaCy model
    (``python -m spacy download en_core_web_sm``)."""

    def __init__(self, language: str = "en", sample: int = 200, min_ratio: float = 0.5, score_threshold: float = 0.4,
                 spacy_model: str = "en_core_web_sm", analyzer=None):
        self.language, self.sample, self.min_ratio, self.threshold = language, sample, min_ratio, score_threshold
        if analyzer is None:
            from presidio_analyzer import AnalyzerEngine
            from presidio_analyzer.nlp_engine import NlpEngineProvider
            nlp = NlpEngineProvider(nlp_configuration={"nlp_engine_name": "spacy", "models": [{"lang_code": language, "model_name": spacy_model}]}).create_engine()
            analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=[language])
        self.analyzer = analyzer

    def detect(self, df: pd.DataFrame) -> List[Detection]:
        out: List[Detection] = []
        for c in df.columns:
            s = df[c].dropna()
            if s.empty or pdt.is_bool_dtype(s) or pdt.is_datetime64_any_dtype(s): continue
            vals = [str(v) for v in (s.sample(self.sample, random_state=0) if len(s) > self.sample else s)]
            hits, scores = Counter(), defaultdict(list)
            for v in vals:
                res = [r for r in self.analyzer.analyze(text=v, language=self.language, entities=list(_MAP), score_threshold=self.threshold) if r.entity_type in _MAP]
                if res:
                    top = max(res, key=lambda r: r.score); hits[top.entity_type] += 1; scores[top.entity_type].append(top.score)
            if not hits: continue
            ent, n = hits.most_common(1)[0]; ratio = n / len(vals)
            if ratio < self.min_ratio: continue
            ours = ENTITIES[_MAP[ent]]
            conf = round(min(0.95, ratio * (sum(scores[ent]) / len(scores[ent])) + 0.1), 2)
            out.append(Detection(str(c), ours.name, ours.category, ours.special, conf, "presidio", round(ratio, 3), None))
        return out
