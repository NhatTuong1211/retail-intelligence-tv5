"""
tests/test_segmentation.py
Kiểm thử tính nhất quán RFM, mô hình phân cụm K-Means và xử lý ngoại lệ đầu vào (TV2).
"""

import numpy as np
import pandas as pd
import pytest

from src.config import PROCESSED_DIR
from src.pipeline import load_rfm_metadata
from src.segmentation import load_segmentation_model, segment_customers


def test_rfm_artifacts_and_reference_date_consistency():
    rfm_meta = load_rfm_metadata()
    assert rfm_meta.get("reference_date") == "2011-12-10"

    rfm_df = pd.read_csv(PROCESSED_DIR / "customer_rfm.csv")
    seg_df = pd.read_csv(PROCESSED_DIR / "customer_segments.csv")

    # Mỗi CustomerID hợp lệ chỉ có đúng 1 dòng RFM
    assert rfm_df["CustomerID"].duplicated().sum() == 0
    assert seg_df["CustomerID"].duplicated().sum() == 0
    assert len(rfm_df) == len(seg_df)
    assert (rfm_df["Frequency"] >= 1).all()
    assert (rfm_df["Monetary"] > 0).all()
    assert (rfm_df["Recency"] >= 1).all()


def test_segment_customers_reproduces_saved_segments():
    scaler, model = load_segmentation_model()
    assert hasattr(scaler, "transform")
    assert hasattr(model, "predict")

    saved_seg = pd.read_csv(PROCESSED_DIR / "customer_segments.csv")
    sample_rfm = saved_seg[["CustomerID", "Recency", "Frequency", "Monetary"]].head(25)
    predicted = segment_customers(sample_rfm)

    assert list(predicted["ClusterID"]) == list(saved_seg["ClusterID"].head(25))
    assert list(predicted["SegmentName"]) == list(saved_seg["SegmentName"].head(25))


def test_segment_customers_invalid_inputs():
    with pytest.raises(TypeError):
        segment_customers(["not_a_dataframe"])  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="không được rỗng"):
        segment_customers(pd.DataFrame(columns=["Recency", "Frequency", "Monetary"]))

    with pytest.raises(ValueError, match="Thiếu các cột RFM"):
        segment_customers(pd.DataFrame({"Recency": [10], "Frequency": [2]}))

    with pytest.raises(ValueError, match="giá trị thiếu"):
        segment_customers(pd.DataFrame({"Recency": [np.nan], "Frequency": [2], "Monetary": [100.0]}))

    with pytest.raises(ValueError, match="không được âm"):
        segment_customers(pd.DataFrame({"Recency": [-1], "Frequency": [2], "Monetary": [100.0]}))
