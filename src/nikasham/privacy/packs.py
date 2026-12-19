"""Geographic privacy policy packs: YAML files describing what each law expects of a dataset."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml

from .regions import to_area

PACK_DIR = Path(__file__).parent / "packs"


@dataclass
class PolicyPack:
    id: str
    name: str
    short: str
    reference: str
    applies_to: List[str]
    checks: List[Dict[str, Any]]
    notes: str = ""

    def applies(self, region: str) -> bool:
        toks = {region.upper(), (to_area(region) or "").upper()}
        return bool(toks & {a.upper() for a in self.applies_to})


def _read(p: Path) -> PolicyPack:
    d = yaml.safe_load(p.read_text())
    return PolicyPack(d["id"], d["name"], d.get("short", d["id"].upper()), d.get("reference", ""),
                      list(d.get("applies_to", [])), list(d.get("checks", [])), d.get("notes", ""))


def available_packs() -> List[str]:
    return sorted(p.stem for p in PACK_DIR.glob("*.yaml"))


def load_pack(pack: Union[str, Path, PolicyPack, dict]) -> PolicyPack:
    """Load a built-in pack by id ("gdpr"), your own YAML file, or a ready PolicyPack / dict."""
    if isinstance(pack, PolicyPack): return pack
    if isinstance(pack, dict):
        return PolicyPack(pack["id"], pack.get("name", pack["id"]), pack.get("short", pack["id"].upper()),
                          pack.get("reference", ""), list(pack.get("applies_to", [])), list(pack.get("checks", [])), pack.get("notes", ""))
    p = Path(str(pack))
    if p.suffix in (".yaml", ".yml") and p.exists(): return _read(p)
    f = PACK_DIR / f"{str(pack).lower()}.yaml"
    if not f.exists(): raise ValueError(f"unknown policy pack {pack!r}; built in: {', '.join(available_packs())}")
    return _read(f)


def packs_for_regions(regions: List[str]) -> List[PolicyPack]:
    """Pick the packs that apply to where your data subjects live. 'DE' -> GDPR, 'IN' -> DPDP, 'US-CA' -> CCPA ..."""
    found: Dict[str, PolicyPack] = {}
    for r in regions:
        for pid in available_packs():
            pk = load_pack(pid)
            if pk.applies(r): found[pk.id] = pk
    return list(found.values())
