"""Nikasham: data quality, governance and privacy checks that run in a notebook and report in plain language.

    import nikasham as nk
    report = nk.run(df, nk.suggest_rules(df), regions=["EU", "IN"], storage_region="eastus")
    report.show()                       # interactive dashboard in Databricks / Fabric / Snowflake / Jupyter
    report.export("out")                # html, xlsx, csv, json, md

    rep = nk.check_documents("knowledge_base/", regions=["EU"])   # AI readiness: documents before they feed a chatbot
"""
from .dataset import Dataset
from .meta import AssetMeta, ColumnMeta, load_meta
from .model import PILLARS, SEVERITIES, Result
from .suite import Suite, run
from .suggest import suggest_rules
from .privacy import mask, protect, scan as scan_pii, load_pack, available_packs, packs_for_regions, to_area
from .governance import baseline
from . import rules, datasets, adapters
from .catalog import catalog
from .report import Report, show
from .easy import check, check_many, history, Workspace
from .usecases import use_cases, register_use_case, UseCase
from .plugins import load_plugins
from .readiness import check_documents, load_documents, scan_text, redact_text, DocumentReport, document_rules

__version__ = "0.5.0"
__all__ = ["catalog", "Dataset", "AssetMeta", "ColumnMeta", "load_meta", "Suite", "run", "suggest_rules", "mask", "protect", "scan_pii",
           "load_pack", "available_packs", "packs_for_regions", "to_area", "baseline", "rules", "datasets", "adapters",
           "Report", "show", "check", "check_many", "history", "Workspace", "use_cases", "register_use_case", "UseCase", "load_plugins",
           "check_documents", "load_documents", "scan_text", "redact_text", "DocumentReport", "document_rules", "Result", "PILLARS", "SEVERITIES", "__version__"]
