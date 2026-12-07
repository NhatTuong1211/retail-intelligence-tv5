"""TV5 integration checks use the provided Retail Intelligence snapshot."""

from pathlib import Path
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"


@pytest.mark.parametrize(
    "name,count",
    [
        ("overview", 3),
        ("segmentation", 4),
        ("recommendation", 2),
        ("strategy", 3),
        ("evaluation", 4),
    ],
)
def test_platform_routes(name, count):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    if name != "overview":
        app.switch_page(f"views/{name}.py").run()
    assert not app.exception and not app.error
    assert len(app.tabs) == count


def test_retail_snapshot():
    sales = pd.read_parquet(
        DATA / "cleaned_retail.parquet", columns=["Revenue", "InvoiceNo", "StockCode"]
    )
    assert (len(sales), sales.InvoiceNo.nunique(), sales.StockCode.nunique()) == (
        522713,
        19777,
        3915,
    )
    assert sales.Revenue.sum() == pytest.approx(10266018.19, abs=0.01)
    segments = pd.read_csv(DATA / "customer_segments.csv")
    assert segments.CustomerID.nunique() == 4334
    assert segments.ClusterID.nunique() == 3
    assert len(pd.read_csv(DATA / "priority_customers.csv")) == 1084
    evaluation = pd.read_csv(DATA / "recommendation_evaluation.csv")
    test = evaluation[evaluation.DatasetSplit == "test"]
    assert (len(test), test.ModelHit.sum(), test.BaselineHit.sum()) == (3325, 488, 70)
