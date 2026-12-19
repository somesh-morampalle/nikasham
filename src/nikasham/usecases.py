"""Ready-made starting points for common kinds of table.

A use case adds sensible expectations for columns it recognises by name (an id that must be unique,
dates that cannot be in the future, an email that must look like one), picks a governance level and,
where it makes sense, a policy pack. Everything it adds is an ordinary rule you can see in the report.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List

import pandas as pd

from . import rules as R


def _cols(df: pd.DataFrame, pattern: str) -> List[str]:
    return [c for c in df.columns if re.search(pattern, str(c).lower())]


_ID = r"(^|_)(id|uuid|guid|key)$"
_DATE = r"(date|_at$|^dob$|birth|created|updated|signup|joined|hired)"


def _id_rules(df, prefix):
    own = _cols(df, rf"^{prefix}(_)?(id|no|number|key|uuid)$") or _cols(df, r"^id$")
    out = []
    for c in own[:1]:
        out += [R.not_null(c, severity="critical"), R.unique(c, severity="critical")]
    return out


def _date_rules(df):
    return [R.no_future_dates(c, mostly=0.99, severity="medium") for c in _cols(df, _DATE)
            if pd.api.types.is_datetime64_any_dtype(df[c]) or df[c].dtype == object][:6]


def _email_rules(df, unique=False):
    out = []
    for c in _cols(df, r"e?-?mail"):
        out.append(R.format(c, kind="email", mostly=0.95, severity="high"))
        if unique: out.append(R.unique(c, severity="medium", mostly=0.98))
    return out


def _phone_rules(df):
    return [R.format(c, kind="phone", mostly=0.9, severity="medium") for c in _cols(df, r"phone|mobile")]


def _age_rules(df):
    return [R.between(c, min=0, max=120, severity="high") for c in _cols(df, r"^age$") if pd.api.types.is_numeric_dtype(df[c])]


def _money_rules(df, pattern=r"amount|total|price|balance|spend|salary|value|revenue|cost"):
    out = []
    for c in _cols(df, pattern):
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            out.append(R.not_null(c, severity="high", mostly=0.99))
    return out


def customers(df):
    return (_id_rules(df, "customer") + _email_rules(df) + _phone_rules(df) + _age_rules(df) + _date_rules(df)
            + [R.no_duplicate_rows(severity="medium"), R.pii_protected()])


def finance(df):
    out = _id_rules(df, "(transaction|txn|payment|invoice)") + _money_rules(df) + _date_rules(df) + [R.no_duplicate_rows(severity="high")]
    out += [R.regex(c, pattern=r"^[A-Z]{3}$", severity="medium") for c in _cols(df, r"^currency")]
    return out + [R.pii_protected()]


def healthcare(df):
    return (_id_rules(df, "patient") + _age_rules(df) + _date_rules(df) + _email_rules(df) + _phone_rules(df)
            + [R.no_duplicate_rows(severity="high"), R.pii_protected()])


def hr(df):
    out = _id_rules(df, "(employee|emp|staff)") + _email_rules(df, unique=True) + _date_rules(df) + _age_rules(df)
    out += [R.between(c, min=0, severity="high") for c in _cols(df, r"salary|pay|compensation") if pd.api.types.is_numeric_dtype(df[c])]
    return out + [R.no_duplicate_rows(severity="medium"), R.pii_protected()]


def orders(df):
    out = _id_rules(df, "order") + _date_rules(df) + [R.no_duplicate_rows(severity="high")]
    out += [R.between(c, min=1, severity="high") for c in _cols(df, r"^(qty|quantity)$") if pd.api.types.is_numeric_dtype(df[c])]
    out += [R.between(c, min=0, severity="high") for c in _cols(df, r"price|total|amount|discount|shipping") if pd.api.types.is_numeric_dtype(df[c])]
    return out


def marketing(df):
    out = _email_rules(df, unique=True) + _phone_rules(df) + _date_rules(df)
    out += [R.not_null(c, severity="high") for c in _cols(df, r"consent|opt_?in|subscribed")]
    return out + [R.no_duplicate_rows(severity="medium"), R.pii_protected()]


@dataclass
class UseCase:
    id: str
    title: str
    for_tables: str
    checks: str
    build: Callable[[pd.DataFrame], list] = field(repr=False)
    governance: str = "basic"
    policies: List[str] = field(default_factory=list)


USE_CASES: Dict[str, UseCase] = {u.id: u for u in [
    UseCase("customers", "Customer table", "Customers, accounts, members", "A unique customer id, email and phone formats, believable ages, no future dates, no duplicate rows, personal data protected", customers, "standard"),
    UseCase("finance", "Transactions and payments", "Transactions, payments, invoices, ledgers", "A unique transaction id, amounts present, no future dates, three-letter currency codes, no duplicate rows, personal data protected", finance, "strict"),
    UseCase("healthcare", "Patient and clinical data", "Patients, visits, lab results", "A unique patient id, believable ages, no future dates, no duplicate rows, personal data protected, HIPAA starting pack", healthcare, "strict", ["hipaa"]),
    UseCase("hr", "People and payroll", "Employees, payroll, hiring", "A unique employee id, unique work email, no negative pay, no future dates, personal data protected", hr, "standard"),
    UseCase("orders", "Orders and sales", "Orders, line items, shipments", "A unique order id, quantities of at least 1, prices and totals not negative, no future dates, no duplicate rows", orders, "basic"),
    UseCase("marketing", "Leads and contacts", "Leads, newsletter lists, campaigns", "Valid and unique emails, consent recorded, no duplicate contacts, personal data protected", marketing, "standard"),
]}


def register_use_case(u: "UseCase") -> "UseCase":
    """Add your own use case (or replace a built-in one). ``build(df)`` returns a list of rules."""
    if not isinstance(u, UseCase): raise TypeError("register_use_case() needs a UseCase")
    if u.governance not in ("basic", "standard", "strict", "none"): raise ValueError("governance must be basic, standard, strict or none")
    USE_CASES[u.id.lower()] = u
    return u


def _plugins():
    from .plugins import load_plugins
    load_plugins()


def use_cases() -> pd.DataFrame:
    """The ready-made starting points, one row each."""
    _plugins()
    return pd.DataFrame([{"use_case": u.id, "name": u.title, "good for": u.for_tables, "what it checks": u.checks,
                          "governance": u.governance, "policy pack": ", ".join(u.policies) or "-"} for u in USE_CASES.values()])


def get(name: str) -> UseCase:
    _plugins()
    try:
        return USE_CASES[str(name).lower()]
    except KeyError:
        raise ValueError(f"unknown use case {name!r}. Choose from: {', '.join(USE_CASES)}") from None
