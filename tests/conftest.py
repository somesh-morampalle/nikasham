import pandas as pd, pytest
import nikasham as nk

@pytest.fixture
def df():
    return nk.datasets.sample_customers(300)

@pytest.fixture
def report(df):
    return nk.run(df, nk.suggest_rules(df), metadata=nk.datasets.SAMPLE_METADATA, regions=["EU", "IN"], storage_region="eastus")
