"""Dataset: one tabular asset plus its metadata, from pandas, files, Spark, Snowpark or SQL."""
from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from .meta import AssetMeta, load_meta


class Dataset:
    """Wraps a pandas DataFrame with a name, metadata and optional reference data.

    Notebook engines (Spark, Snowpark) are *sampled* into pandas: checks run on the
    sample, which is fast and keeps raw data inside your platform session.
    """

    def __init__(self, data: pd.DataFrame, name: str = "dataset", metadata=None,
                 references: Optional[Dict[str, pd.DataFrame]] = None, source: str = "pandas",
                 total_rows: Optional[int] = None):
        if not isinstance(data, pd.DataFrame):
            raise TypeError("Dataset needs a pandas DataFrame; use Dataset.from_spark / from_snowpark / from_path")
        self.df = data
        self.meta: AssetMeta = load_meta(metadata)
        self.name = self.meta.name or name
        self.references = references or {}
        self.source = source
        self.total_rows = total_rows if total_rows is not None else len(data)

    @property
    def sampled(self) -> bool:
        return self.total_rows > len(self.df)

    # ---- constructors --------------------------------------------------
    @classmethod
    def from_path(cls, path, name=None, metadata=None, **read_kwargs) -> "Dataset":
        p = Path(path); ext = p.suffix.lower()
        readers = {".csv": pd.read_csv, ".tsv": lambda f, **k: pd.read_csv(f, sep="\t", **k),
                   ".parquet": pd.read_parquet, ".json": pd.read_json, ".xlsx": pd.read_excel,
                   ".jsonl": lambda f, **k: pd.read_json(f, lines=True, **k)}
        if ext not in readers:
            raise ValueError(f"unsupported file type {ext}")
        return cls(readers[ext](p, **read_kwargs), name or p.stem, metadata, source=str(p))

    @classmethod
    def from_spark(cls, sdf, name="spark_table", metadata=None, sample_rows: int = 100_000, seed: int = 42) -> "Dataset":
        """Databricks / Fabric / any PySpark DataFrame. Samples up to ``sample_rows`` rows."""
        total = sdf.count()
        if total > sample_rows:
            warnings.warn(f"Checking a random sample of {sample_rows:,} of {total:,} rows.")
            sdf = sdf.sample(False, min(1.0, sample_rows / total * 1.1), seed).limit(sample_rows)
        return cls(sdf.toPandas(), name, metadata, source="spark", total_rows=total)

    @classmethod
    def from_snowpark(cls, sp_df, name="snowflake_table", metadata=None, sample_rows: int = 100_000) -> "Dataset":
        """Snowflake Snowpark DataFrame (Snowflake notebooks / worksheets)."""
        total = sp_df.count()
        pdf = (sp_df.limit(sample_rows) if total > sample_rows else sp_df).to_pandas()
        pdf.columns = [str(c).strip('"') for c in pdf.columns]
        return cls(pdf, name, metadata, source="snowpark", total_rows=total)

    @classmethod
    def from_sql(cls, query: str, connection, name="query", metadata=None) -> "Dataset":
        """Any DB-API / SQLAlchemy connection."""
        return cls(pd.read_sql(query, connection), name, metadata, source="sql")

    def add_reference(self, name: str, data) -> "Dataset":
        self.references[name] = data if isinstance(data, pd.DataFrame) else pd.DataFrame({name: list(data)})
        return self

    def __repr__(self) -> str:
        return f"Dataset({self.name!r}, rows={len(self.df):,}, cols={self.df.shape[1]}, source={self.source})"
