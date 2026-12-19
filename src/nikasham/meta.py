"""Asset metadata (owner, retention, classification...) validated with pydantic."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml
from pydantic import BaseModel, ConfigDict, Field


class ColumnMeta(BaseModel):
    model_config = ConfigDict(extra="allow")
    description: Optional[str] = None
    classification: Optional[str] = None      # e.g. public / internal / confidential / restricted
    protection: Optional[str] = None          # masked | hashed | encrypted | tokenized | removed | none
    tags: List[str] = Field(default_factory=list)
    glossary_term: Optional[str] = None
    pii: Optional[bool] = None


class AssetMeta(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: Optional[str] = None
    owner: Optional[str] = None
    steward: Optional[str] = None
    description: Optional[str] = None
    domain: Optional[str] = None
    classification: Optional[str] = None
    retention_days: Optional[int] = None
    lawful_basis: Optional[str] = None        # consent | contract | legitimate_interest | legal_obligation ...
    storage_region: Optional[str] = None      # country code or cloud region, e.g. "IN", "eastus", "eu-west-1"
    subject_regions: List[str] = Field(default_factory=list)   # where the data subjects live
    subject_key: Optional[str] = None         # column used to find one person's rows (access / erasure requests)
    source_system: Optional[str] = None
    upstream: List[str] = Field(default_factory=list)
    downstream: List[str] = Field(default_factory=list)
    certified: Optional[bool] = None
    tags: List[str] = Field(default_factory=list)
    contract: Optional[Dict[str, Any]] = None  # {"columns": {"id": "int", ...}}
    columns: Dict[str, ColumnMeta] = Field(default_factory=dict)

    def column(self, name: str) -> ColumnMeta:
        return self.columns.get(name) or ColumnMeta()


def load_meta(src: Union[None, str, Path, dict, AssetMeta]) -> AssetMeta:
    if src is None:
        return AssetMeta()
    if isinstance(src, AssetMeta):
        return src
    if isinstance(src, (str, Path)):
        data = yaml.safe_load(Path(src).read_text()) or {}
    else:
        data = dict(src)
    if "asset" in data and isinstance(data["asset"], dict):   # {asset: {...}, columns: {...}} layout
        flat = dict(data["asset"]); flat["columns"] = data.get("columns", {})
        data = flat
    return AssetMeta(**data)
