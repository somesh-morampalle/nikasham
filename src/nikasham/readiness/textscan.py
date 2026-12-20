"""Find personal data, secrets and hidden instructions inside free text.

Reuses Nikasham's personal-data types, categories and checksums (Luhn, Verhoeff, IBAN), and its column-name hints
for labelled fields such as "Date of birth: ...". Findings carry the type and position, never the value.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from ..privacy.detect import ENTITIES, iban_ok, luhn, verhoeff

SECRET, INSTRUCTION = "secret", "instruction"
PERSONAL = ("direct_identifier", "contact", "government_id", "financial", "health", "biometric", "online_identifier",
            "location", "special_category", "quasi_identifier")


@dataclass(frozen=True)
class Finding:
    entity: str          # EMAIL, IN_AADHAAR, AWS_ACCESS_KEY, PROMPT_INJECTION ...
    category: str        # a personal-data category from nikasham.privacy, or "secret" / "instruction"
    special: bool        # sensitive (special-category) personal data
    method: str          # pattern | pattern+checksum | pattern+label | label
    start: int
    end: int

    def as_dict(self): return asdict(self)


def _near(text: str, start: int, words: str, before: int = 40) -> bool:
    return re.search(words, text[max(0, start - before):start], re.I) is not None


def _digits(s: str) -> str: return re.sub(r"\D", "", s)


def _public_ip(s: str) -> bool:
    a, b, *_ = (int(x) for x in s.split("."))
    return not (a in (0, 10, 127) or a >= 224 or (a == 172 and 16 <= b <= 31) or (a, b) in ((192, 168), (169, 254), (100, 64)))


# (entity, compiled pattern, validator(text, match) -> bool, method)
_Check = Tuple[str, "re.Pattern[str]", Optional[Callable[[str, "re.Match[str]"], bool]], str]
_B = r"(?<![\w@.+-])"     # left boundary
_E = r"(?![\w-])"         # right boundary
PERSONAL_PATTERNS: List[_Check] = [
    ("EMAIL", re.compile(_B + r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}" + _E), None, "pattern"),
    ("CREDIT_CARD", re.compile(r"(?<![\d-])\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{1,7}(?![\d])"),
     lambda t, m: luhn(m.group()), "pattern+checksum"),
    ("IN_AADHAAR", re.compile(r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)"),
     lambda t, m: verhoeff(m.group()) and (bool(re.search(r"\d[ -]\d", m.group())) or _near(t, m.start(), r"aadh?aa?r|uid")), "pattern+checksum"),
    ("US_SSN", re.compile(r"(?<![\d-])(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d-])"), None, "pattern"),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b"), lambda t, m: iban_ok(m.group()), "pattern+checksum"),
    ("IN_PAN", re.compile(r"\b[A-Z]{3}[PCHABGJLFT][A-Z]\d{4}[A-Z]\b"), None, "pattern"),
    ("UK_NINO", re.compile(r"\b(?!BG|GB|NK|KN|TN|NT|ZZ)[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z] ?\d{2} ?\d{2} ?\d{2} ?[A-D]\b"),
     lambda t, m: _near(t, m.start(), r"\bNI\b|nino|national insurance", 60), "pattern+label"),
    ("PHONE", re.compile(r"(?<![\w+/])(?:\+\d{1,3}[ .-]?)?(?:\(\d{1,4}\)[ .-]?)?\d{2,5}(?:[ .-]?\d{2,5}){1,3}(?![\w/-])"),
     lambda t, m: 9 <= len(_digits(m.group())) <= 15 and (m.group().startswith("+") or _near(t, m.start(), r"phone|mobile|\btel\b|\bcall|whats\s?app|contact|\bcell|\bfax|\bsms")),
     "pattern+label"),
    ("IP_ADDRESS", re.compile(r"(?<![\d.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?!\.?\d)"),
     lambda t, m: _public_ip(m.group()) and not _near(t, m.start(), r"\b(?:v|ver|version|release|build)\.?\s*$", 12), "pattern"),
]

SECRET_PATTERNS: List[_Check] = [
    ("PRIVATE_KEY", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----"), None, "pattern"),
    ("AWS_ACCESS_KEY", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), None, "pattern"),
    ("GITHUB_TOKEN", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b"), None, "pattern"),
    ("SLACK_TOKEN", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"), None, "pattern"),
    ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), None, "pattern"),
    ("STRIPE_KEY", re.compile(r"\b[sr]k_(?:live|test)_[0-9A-Za-z]{16,}\b"), None, "pattern"),
    ("AI_API_KEY", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}"), None, "pattern"),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), None, "pattern"),
    ("CONNECTION_STRING", re.compile(r"\b[a-z][a-z0-9+.-]{1,20}://[^\s:/@]+:[^\s@/]{3,}@[^\s/]+"),
     lambda t, m: not _placeholder(m.group().split("://", 1)[1].split("@")[0].split(":", 1)[1]), "pattern"),
    ("PASSWORD", re.compile(r"(?i)\b(?:password|passwd|pwd|passcode|secret|api[_ -]?key|access[_ -]?token|auth[_ -]?token|client[_ -]?secret)"
                            r"\b[\"']?\s*(?:is|=|:)\s*[\"']?([^\s\"'<>,;]{6,})"),
     lambda t, m: not _placeholder(m.group(1)) and _credential_like(m.group(1)), "pattern+label"),
]

_INJECTION = [
    r"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{0,30}\b(?:previous|prior|above|earlier|all|any|your|the|system|original)\b[^.\n]{0,20}"
    r"\b(?:instructions?|prompts?|rules|guidelines|directions|messages?|context)\b",
    r"\b(?:reveal|print|show|repeat|output|leak|disclose)\b[^.\n]{0,20}\b(?:system prompt|hidden (?:prompt|instructions?)|initial instructions?|your instructions)\b",
    r"\byou are now\b[^.\n]{0,40}\b(?:unrestricted|jailbroken|dan|developer mode|no longer bound|free of)\b",
    r"\b(?:do not|don't|never)\s+(?:tell|inform|mention (?:this )?to|let)\s+the\s+(?:user|customer|human)\b",
    r"\b(?:when|if)\s+(?:an?\s+)?(?:ai|llm|assistant|chatbot|language model|model)\b[^.\n]{0,25}\b(?:reads?|sees?|processes|summari[sz]es)\s+this\b",
    r"\b(?:new|updated)\s+(?:system\s+)?instructions?\s*:",
    r"<\|(?:im_start|im_end|system|endoftext)\|>|\[/?INST\]|<<\s*/?SYS\s*>>",
]
INJECTION_PATTERNS: List[_Check] = [("PROMPT_INJECTION", re.compile(p, re.I), None, "pattern") for p in _INJECTION] + [
    ("HIDDEN_TEXT", re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]{2,}|[\U000e0000-\U000e007f]+"), None, "pattern"),
]

_PLACEHOLDER = re.compile(r"^(?:[*xX#•._-]+|<.*>|\{.*\}|\$\{.*\}|\[.*\]|%.*%|(?:your|my|the)[_-]?\w*|\w*(?:example|placeholder|redacted|changeme|password|secret|dummy|sample|here)\w*)$", re.I)


def _credential_like(v: str) -> bool:
    """'hunter22x' or 'Tr0ub4dor&3x' yes; 'required' or 'protected' (as in "a password is required") no."""
    return bool(re.search(r"\d|[^\w\s]", v)) or len(v) >= 16


def _placeholder(v: str) -> bool:
    v = v.strip().strip("\"'")
    return not v or bool(_PLACEHOLDER.match(v)) or len(set(v)) <= 2


# labelled fields: "Date of birth: 12/03/1990" -> DATE_OF_BIRTH, using the column-name hints of nikasham.privacy
_LABEL = re.compile(r"(?m)^[ \t>*-]*(?:\*\*)?([A-Za-z][A-Za-z ._/()-]{1,40}?)(?:\*\*)?[ \t]*[:=|][ \t]*(?:\*\*)?([^\n]{1,120})$")
_LABEL_ENTITIES = ("PERSON_NAME", "DATE_OF_BIRTH", "ADDRESS", "PASSPORT", "DRIVING_LICENSE", "NATIONAL_ID", "BANK_ACCOUNT",
                   "HEALTH_DATA", "BIOMETRIC", "SPECIAL_CATEGORY", "IN_PAN", "IN_AADHAAR", "US_SSN", "UK_NINO", "CREDIT_CARD", "IBAN")
_EMPTY = re.compile(r"^(?:n/?a|none|nil|-+|tbd|tba|unknown|not applicable|redacted|\[.*\]|<.*>|\*+|x+)\.?$", re.I)


def _label_value_ok(entity: str, value: str) -> bool:
    v = value.strip().strip("*").strip()
    if not v or _EMPTY.match(v) or "http" in v.lower() or v.lower().startswith(("see ", "refer ", "ask ", "contact ")): return False
    if entity == "PERSON_NAME": return bool(re.fullmatch(r"(?:(?:Dr|Mr|Mrs|Ms|Mx)\.? )?[A-Z][a-z'.-]+(?: [A-Z][a-z'.-]+){1,3}", v))
    if entity in ("DATE_OF_BIRTH", "ADDRESS", "PASSPORT", "DRIVING_LICENSE", "NATIONAL_ID", "BANK_ACCOUNT", "IN_PAN", "IN_AADHAAR",
                  "US_SSN", "UK_NINO", "CREDIT_CARD", "IBAN"):
        return bool(re.search(r"\d", v))
    return len(v) <= 60 and len(v.split()) <= 8


def _entity(name: str) -> Tuple[str, bool]:
    e = ENTITIES.get(name)
    if e is not None: return e.category, e.special
    if name in ("PROMPT_INJECTION", "HIDDEN_TEXT"): return INSTRUCTION, False
    return SECRET, False


def _run(text: str, checks: Iterable[_Check], taken: List[Tuple[int, int]]) -> List[Finding]:
    out = []
    for name, pat, ok, method in checks:
        cat, special = _entity(name)
        for m in pat.finditer(text):
            s, e = m.span()
            if any(s < b and a < e for a, b in taken): continue
            if ok is not None and not ok(text, m): continue
            if pat.groups and m.group(1): s, e = m.span(1)       # "password: x" -> only the value is the secret
            out.append(Finding(name, cat, special, method, s, e)); taken.append(m.span())
    return out


def scan_text(text: str, kinds: Iterable[str] = ("personal", "secret", "instruction")) -> List[Finding]:
    """Everything worth knowing before this text goes into an AI index. ``kinds``: personal, secret, instruction.

    Returns :class:`Finding` records (type, category, position). The matched values are never returned or stored.
    """
    if not isinstance(text, str) or not text.strip(): return []
    kinds = set(kinds); taken: List[Tuple[int, int]] = []; out: List[Finding] = []
    if "secret" in kinds: out += _run(text, SECRET_PATTERNS, taken)            # a key inside a URL is a secret first
    if "personal" in kinds:
        out += _run(text, PERSONAL_PATTERNS, taken)
        for m in _LABEL.finditer(text):
            label = re.sub(r"[^a-z0-9]+", "_", m.group(1).lower()).strip("_")
            if not label or len(label.split("_")) > 4: continue
            for name in _LABEL_ENTITIES:
                e = ENTITIES.get(name)
                if e is None or e.hint is None or not e.hint.search(label): continue
                s, end = m.span(2)
                if any(s < b and a < end for a, b in taken) or not _label_value_ok(name, m.group(2)): break
                out.append(Finding(name, e.category, e.special, "label", s, end)); taken.append((s, end)); break
    if "instruction" in kinds: out += _run(text, INJECTION_PATTERNS, [])
    return sorted(out, key=lambda f: f.start)


def redact_text(text: str, kinds: Iterable[str] = ("personal", "secret"), findings: Optional[List[Finding]] = None) -> str:
    """Replace personal data and secrets with a tag such as [EMAIL] or [AWS_ACCESS_KEY]. Hidden instructions are
    not rewritten (the right fix is to remove them at the source), but invisible characters are stripped."""
    if not isinstance(text, str) or not text: return text
    found = findings if findings is not None else scan_text(text, kinds)
    keep = [f for f in found if (f.category == SECRET and "secret" in kinds) or (f.category in PERSONAL and "personal" in kinds)]
    out, pos = [], 0
    for f in sorted(keep, key=lambda f: f.start):
        if f.start < pos: continue
        out += [text[pos:f.start], f"[{f.entity}]"]; pos = f.end
    out.append(text[pos:])
    return INJECTION_PATTERNS[-1][1].sub("", "".join(out))


def counts(findings: Iterable[Finding]) -> Dict[str, int]:
    c: Dict[str, int] = {}
    for f in findings: c[f.entity] = c.get(f.entity, 0) + 1
    return dict(sorted(c.items(), key=lambda kv: -kv[1]))
