"""OpenLineage: publish quality results as standard data-quality facets, so Marquez, DataHub, Atlan etc. can show them."""
from __future__ import annotations

import datetime as dt
import json
import uuid
from typing import Any, Dict, Optional
from urllib import request

PRODUCER = "https://github.com/nikasham/nikasham"


def to_openlineage(report, namespace: str = "nikasham", job_name: Optional[str] = None, dataset_namespace: Optional[str] = None,
                   run_id: Optional[str] = None) -> Dict[str, Any]:
    """Build a COMPLETE RunEvent with dataQualityAssertions and dataQualityMetrics facets (verify against your OpenLineage version)."""
    ds = report.dataset; df = ds.df
    assertions = [{"assertion": r.name, "success": r.passed, **({"column": r.column} if r.column else {})} for r in report.results if r.domain == "quality"]
    col_metrics = {c: {"nullCount": int(df[c].isna().sum()), "distinctCount": int(df[c].nunique(dropna=True))} for c in df.columns}
    prod = {"_producer": PRODUCER}
    facets = {
        "dataQualityAssertions": {**prod, "_schemaURL": "https://openlineage.io/spec/facets/1-0-1/DataQualityAssertionsDatasetFacet.json#/$defs/DataQualityAssertionsDatasetFacet", "assertions": assertions},
        "dataQualityMetrics": {**prod, "_schemaURL": "https://openlineage.io/spec/facets/1-0-2/DataQualityMetricsInputDatasetFacet.json#/$defs/DataQualityMetricsInputDatasetFacet",
                               "rowCount": int(ds.total_rows), "columnMetrics": col_metrics},
    }
    return {"eventType": "COMPLETE", "eventTime": dt.datetime.now(dt.timezone.utc).isoformat(), "run": {"runId": run_id or str(uuid.uuid4())},
            "job": {"namespace": namespace, "name": job_name or f"nikasham.{ds.name}"},
            "inputs": [], "outputs": [{"namespace": dataset_namespace or namespace, "name": ds.name, "facets": facets}],
            "producer": PRODUCER, "schemaURL": "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent"}


def send(event: Dict[str, Any], url: str, timeout: float = 10.0) -> int:
    """POST an event to an OpenLineage endpoint, e.g. http://marquez:5000/api/v1/lineage."""
    req = request.Request(url, data=json.dumps(event).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with request.urlopen(req, timeout=timeout) as r:
        return r.status
