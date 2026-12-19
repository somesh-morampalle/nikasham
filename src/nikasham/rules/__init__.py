"""``nikasham.rules``: every rule is available as a lower-case function, e.g. ``rules.not_null("email")``."""
from .base import REGISTRY, Rule, RowRule, register
from . import quality as _quality  # noqa: F401
from .quality import PATTERNS, psi  # noqa: F401

# governance and privacy rules register themselves on import
from ..governance import rules as _gov  # noqa: F401,E402
from ..privacy import rules as _priv  # noqa: F401,E402

for _type, _cls in list(REGISTRY.items()):
    globals()[_type] = _cls

__all__ = sorted(REGISTRY) + ["REGISTRY", "Rule", "RowRule", "register", "PATTERNS", "psi"]
