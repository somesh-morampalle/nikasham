"""PII detection: value patterns (with checksums) + column-name hints. Optional Presidio engine."""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from pandas.api import types as pdt

# ------------------------------------------------------------------ validators
def luhn(s: str) -> bool:
    d = [int(c) for c in re.sub(r"\D", "", s)]
    if not 13 <= len(d) <= 19: return False
    chk = 0
    for i, n in enumerate(reversed(d)):
        if i % 2: n = n * 2 - 9 if n * 2 > 9 else n * 2
        chk += n
    return chk % 10 == 0

_VD = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],
       [5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_VP = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],
       [4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]

def verhoeff(s: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(re.sub(r"\D", "", s))):
        c = _VD[c][_VP[i % 8][int(ch)]]
    return c == 0

def iban_ok(s: str) -> bool:
    t = re.sub(r"\s", "", s).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", t): return False
    r = t[4:] + t[:4]
    return int("".join(str(int(c, 36)) for c in r)) % 97 == 1

def _digits(n): return lambda s: len(re.sub(r"\D", "", s)) == n

# ------------------------------------------------------------------ entities
@dataclass(frozen=True)
class Entity:
    name: str
    category: str            # direct_identifier | contact | government_id | financial | health | biometric |
                             # online_identifier | location | special_category | quasi_identifier
    special: bool = False    # "special category" / "sensitive" personal data
    pattern: Optional[re.Pattern] = None
    validator: object = None
    hint: Optional[re.Pattern] = None   # column-name hint
    order: int = 50          # lower = checked first when ratios tie


def _h(p): return re.compile(p, re.I)
ENTITIES: Dict[str, Entity] = {e.name: e for e in [
    Entity("CREDIT_CARD", "financial", pattern=re.compile(r"^\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{1,7}$"), validator=luhn,
           hint=_h(r"(credit|debit|card).*(no|num|number)|^card$|cc_?num"), order=1),
    Entity("IN_AADHAAR", "government_id", pattern=re.compile(r"^[2-9]\d{3}\s?\d{4}\s?\d{4}$"), validator=verhoeff,
           hint=_h(r"aadh?aa?r|uidai"), order=2),
    Entity("US_SSN", "government_id", pattern=re.compile(r"^(?!000|666|9\d\d)\d{3}-?(?!00)\d{2}-?(?!0000)\d{4}$"),
           hint=_h(r"(^|_)ssn(_|$)|social_?sec"), order=3),
    Entity("IBAN", "financial", pattern=re.compile(r"^[A-Za-z]{2}\d{2}[A-Za-z0-9 ]{11,40}$"), validator=iban_ok, hint=_h(r"iban"), order=4),
    Entity("IN_PAN", "government_id", pattern=re.compile(r"^[A-Z]{5}\d{4}[A-Z]$"), hint=_h(r"(^|_)pan(_|$)|pan_?(no|number|card)"), order=5),
    Entity("UK_NINO", "government_id", pattern=re.compile(r"^[A-CEGHJ-PR-TW-Z]{2}\d{6}[A-D]$"), hint=_h(r"nino|national_?insurance"), order=6),
    Entity("EMAIL", "contact", pattern=re.compile(r"^[\w.+'-]+@[\w-]+(\.[\w-]+)+$"), hint=_h(r"e[-_ ]?mail"), order=7),
    Entity("IP_ADDRESS", "online_identifier", pattern=re.compile(r"^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$"),
           hint=_h(r"(^|_)ip(_?addr(ess)?)?($|_)"), order=8),
    Entity("PHONE", "contact", pattern=re.compile(r"^\+?\d[\d\s().-]{7,17}\d$"), validator=lambda s: 9 <= len(re.sub(r"\D", "", s)) <= 15,
           hint=_h(r"phone|mobile|msisdn|(^|_)tel(ephone)?($|_)|contact_?no"), order=20),
    # name-hint only entities
    Entity("PERSON_NAME", "direct_identifier", hint=_h(r"^(name|full_?name)$|(first|last|middle|sur|given|family|customer|patient|employee|person|user|member)_?name")),
    Entity("ADDRESS", "contact", hint=_h(r"^(street|address|addr)|(home|mailing|billing|street|postal)_?addr|street")),
    Entity("POSTAL_CODE", "quasi_identifier", hint=_h(r"zip|postal|pin_?code|postcode")),
    Entity("DATE_OF_BIRTH", "quasi_identifier", hint=_h(r"(^|_)dob($|_)|birth")),
    Entity("GENDER", "quasi_identifier", hint=_h(r"^(gender|sex)$")),
    Entity("AGE", "quasi_identifier", hint=_h(r"^age$|(^|_)age_?(years)?$")),
    Entity("PASSPORT", "government_id", hint=_h(r"passport")),
    Entity("DRIVING_LICENSE", "government_id", hint=_h(r"driv(er|ing)_?licen[cs]e|(^|_)dl_?(no|num)")),
    Entity("NATIONAL_ID", "government_id", hint=_h(r"national_?id|tax_?id|(^|_)nid($|_)|voter_?id")),
    Entity("BANK_ACCOUNT", "financial", hint=_h(r"(bank_?)?acc(oun)?t_?(no|num|number)|ifsc|routing_?num|sort_?code")),
    Entity("GEO_LOCATION", "location", hint=_h(r"(^|_)lat(itude)?($|_)|(^|_)(lon|lng|long(itude)?)($|_)|gps|geo_?(loc|point)")),
    Entity("DEVICE_ID", "online_identifier", hint=_h(r"device_?id|imei|mac_?addr|advertising_?id|cookie|user_?agent")),
    Entity("HEALTH_DATA", "health", True, hint=_h(r"diagnos|medical|(^|_)icd|prescription|disease|medication|treatment|(^|_)mrn($|_)|health|allerg|blood_?group|disabilit")),
    Entity("BIOMETRIC", "biometric", True, hint=_h(r"fingerprint|biometric|face_?(id|print|template)|retina|iris|voiceprint")),
    Entity("SPECIAL_CATEGORY", "special_category", True,
           hint=_h(r"(^|_)race($|_)|ethnic|religio|caste|political|sexual|orientation|trade_?union|union_?member")),
]}

@dataclass
class Detection:
    column: str
    entity: str
    category: str
    special: bool
    confidence: float
    method: str                  # pattern | name | pattern+name | presidio
    match_ratio: float
    protection: Optional[str]    # how the values are protected (declared or detected), or None

    def as_row(self): return asdict(self)


_MASKED = re.compile(r"[*xX#•]{3,}")
_HEX = re.compile(r"^[0-9a-f]{32,128}$")
def detect_protection(values: List[str]) -> Optional[str]:
    if not values: return None
    n = len(values)
    if sum(bool(_HEX.match(v)) for v in values) / n > 0.8: return "hashed"
    if sum(v.startswith("tok_") for v in values) / n > 0.8: return "tokenized"
    if sum(v.startswith(("enc:", "gAAAA")) for v in values) / n > 0.8: return "encrypted"
    if sum(bool(_MASKED.search(v)) for v in values) / n > 0.6: return "masked"
    return None


def _as_text(s: pd.Series, limit=2000) -> List[str]:
    s = s.dropna()
    if len(s) > limit: s = s.sample(limit, random_state=0)
    if pdt.is_float_dtype(s):
        s = s[np.isfinite(s)]
        s = s[(s == s.round()) & (s.abs() < 9e18)].astype("int64")
    return [str(v).strip() for v in s if str(v).strip()]


def scan(df: pd.DataFrame, meta=None, detector=None, min_ratio: float = 0.6) -> List[Detection]:
    """Find personal data. Returns one Detection per column that looks like PII.

    ``detector``: optional engine, e.g. ``nikasham.adapters.presidio.PresidioDetector()``; its findings are merged in.
    """
    out: Dict[str, Detection] = {}
    for col in df.columns:
        cm = meta.column(col) if meta is not None else None
        vals = _as_text(df[col])
        protection = (cm.protection if cm and cm.protection else None) or detect_protection(vals)
        norm = re.sub(r"[^a-z0-9]+", "_", str(col).lower()).strip("_")
        best = None
        for e in sorted(ENTITIES.values(), key=lambda x: x.order):
            by_name = bool(e.hint and e.hint.search(norm))
            ratio = 0.0
            if e.pattern is not None and vals and not (protection in ("masked", "hashed", "tokenized", "encrypted")):
                ok = [v for v in vals if e.pattern.match(v) and (e.validator is None or e.validator(v))]
                ratio = len(ok) / len(vals)
            by_value = ratio >= min_ratio
            if not (by_name or by_value): continue
            if by_value and by_name: conf, method = max(ratio, 0.9), "pattern+name"
            elif by_value: conf, method = ratio * 0.95, "pattern"
            else: conf, method = 0.6, "name"
            cand = Detection(str(col), e.name, e.category, e.special, round(conf, 2), method, round(ratio, 3), protection)
            if best is None or cand.confidence > best.confidence + 1e-9: best = cand
        if cm is not None and cm.pii and best is None:
            best = Detection(str(col), "DECLARED_PII", "direct_identifier", False, 1.0, "declared", 0.0, protection)
        if best: out[str(col)] = best
    if detector is not None:
        for d in detector.detect(df):
            cur = out.get(d.column)
            if cur is None or d.confidence > cur.confidence:
                d.protection = d.protection or (cur.protection if cur else None)
                out[d.column] = d
    return list(out.values())
