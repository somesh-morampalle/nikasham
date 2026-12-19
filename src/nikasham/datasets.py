"""Sample data with deliberate problems, for demos and tests."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .privacy.detect import _VD, _VP


def _aadhaar(rng) -> str:
    base = [int(rng.integers(2, 10))] + [int(x) for x in rng.integers(0, 10, 10)]
    for chk in range(10):                     # find the Verhoeff check digit
        c = 0
        for i, d in enumerate(reversed(base + [chk])): c = _VD[c][_VP[i % 8][d]]
        if c == 0: return "".join(map(str, base + [chk]))


def _card(rng) -> str:
    d = [4] + [int(x) for x in rng.integers(0, 10, 14)]
    for chk in range(10):
        t = d + [chk]; s = 0
        for i, n in enumerate(reversed(t)):
            if i % 2: n = n * 2 - 9 if n * 2 > 9 else n * 2
            s += n
        if s % 10 == 0: return "".join(map(str, t))


def sample_customers(n: int = 500, dirty: bool = True, seed: int = 7) -> pd.DataFrame:
    """A customer table with personal data. dirty=True adds duplicates, bad emails, nulls, negatives and stale rows."""
    rng = np.random.default_rng(seed)
    first = ["Asha", "Ravi", "Meera", "Arjun", "Sara", "John", "Lena", "Omar", "Mia", "Kabir"]; last = ["Rao", "Shah", "Iyer", "Khan", "Smith", "Mehta", "Nair", "Das"]
    ids = np.arange(1001, 1001 + n)
    names = [f"{rng.choice(first)} {rng.choice(last)}" for _ in range(n)]
    age = rng.integers(18, 80, n)
    now = pd.Timestamp.now().normalize()
    df = pd.DataFrame({
        "customer_id": ids,
        "full_name": names,
        "email": [f"{nm.lower().replace(' ', '.')}{i}@example.com" for nm, i in zip(names, ids)],
        "phone": [f"+91 9{rng.integers(100000000, 999999999)}" for _ in range(n)],
        "age": age,
        "dob": [(now - pd.Timedelta(days=int(a) * 365 + int(rng.integers(0, 360)))).date().isoformat() for a in age],
        "gender": rng.choice(["F", "M", "X"], n),
        "aadhaar_number": [_aadhaar(rng) for _ in range(n)],
        "credit_card": [_card(rng) for _ in range(n)],
        "ip_address": [".".join(map(str, rng.integers(1, 255, 4))) for _ in range(n)],
        "country": rng.choice(["IN", "DE", "US", "GB"], n),
        "postal_code": [str(rng.integers(100000, 999999)) for _ in range(n)],
        "diagnosis": rng.choice(["asthma", "diabetes", "none", "hypertension"], n),
        "monthly_spend": np.round(rng.gamma(2.0, 400.0, n), 2),
        "status": rng.choice(["active", "closed", "paused"], n, p=[.7, .2, .1]),
        "signup_date": [(now - pd.Timedelta(days=int(d))).date().isoformat() for d in rng.integers(30, 900, n)],
    })
    df["closed_at"] = np.where(df.status == "closed", df.signup_date, None)
    df["updated_at"] = now - pd.to_timedelta(rng.integers(0, 6 * 3600, n), unit="s")
    if dirty:
        df.loc[3, "customer_id"] = df.loc[2, "customer_id"]                      # duplicate key
        df.loc[[5, 9, 14, 21], "email"] = ["not-an-email", "a@b", None, "x y@example.com"]
        df.loc[[7, 8, 30], "age"] = [-4, 212, 150]
        df.loc[10:24, "phone"] = None
        df.loc[[40, 41], "country"] = ["india", "Germany"]
        df.loc[[50, 51], "monthly_spend"] = [-120.0, 98000.0]
        df.loc[60:64, "closed_at"] = None; df.loc[60:64, "status"] = "closed"
        df.loc[70, "gender"] = "robot"
        df.loc[100:104, "age"] = [12, 14, 15, 9, 16]                                # minors
        df["updated_at"] = df["updated_at"] - pd.Timedelta(days=2)               # stale feed
    return df


SAMPLE_METADATA = {
    "name": "customers", "owner": "data-platform@example.com", "description": "Customer master with contact and health attributes",
    "domain": "Customer", "retention_days": 1095, "lawful_basis": "consent", "storage_region": "eastus", "subject_regions": ["EU", "IN"],
    "columns": {"customer_id": {"description": "Primary key"}, "email": {"description": "Contact email", "classification": "confidential"},
                "credit_card": {"protection": "none"}},
}
