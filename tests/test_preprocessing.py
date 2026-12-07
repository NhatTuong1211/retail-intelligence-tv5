"""
tests/test_preprocessing.py
Kiểm thử đơn vị và kiểm tra dữ liệu đầu ra cho module tiền xử lý & thống kê doanh thu (TV1).
"""

import pandas as pd
import pytest

from src.analytics import (
    filter_retail_data,
    get_dashboard_kpis,
    get_product_pareto,
    load_retail_data,
)
from src.config import CLEANED_CUSTOMER_DATA_PATH, CLEANED_DATA_PATH
from src.preprocessing import (
    EXCLUDED_STOCK_CODES,
    get_data_quality_summary,
    validate_input_data,
)


def test_validate_input_data_rejects_missing_columns():
    bad_df = pd.DataFrame({"InvoiceNo": ["536365"], "StockCode": ["85123A"]})
    with pytest.raises(ValueError, match="thiếu các cột bắt buộc"):
        validate_input_data(bad_df)


def test_validate_input_data_rejects_empty_dataframe():
    empty_df = pd.DataFrame(
        columns=[
            "InvoiceNo",
            "StockCode",
            "Description",
            "Quantity",
            "InvoiceDate",
            "UnitPrice",
            "CustomerID",
            "Country",
        ]
    )
    with pytest.raises(ValueError, match="không có bản ghi"):
        validate_input_data(empty_df)


def test_get_data_quality_summary_counts_correctly():
    sample_df = pd.DataFrame(
        {
            "InvoiceNo": ["536365", "536365", "C536366"],
            "StockCode": ["85123A", "85123A", "22632"],
            "Description": ["ITEM A", "ITEM A", "ITEM B"],
            "Quantity": [6, 6, -2],
            "InvoiceDate": pd.to_datetime(["2010-12-01", "2010-12-01", "2010-12-02"]),
            "UnitPrice": [2.55, 2.55, 0.0],
            "CustomerID": ["17850", "17850", None],
            "Country": ["United Kingdom", "United Kingdom", "United Kingdom"],
            "Revenue": [15.3, 15.3, 0.0],
        }
    )
    summary = get_data_quality_summary(sample_df, "UnitTest")
    assert summary["Total_Rows"] == 3
    assert summary["Duplicate_Rows"] == 1
    assert summary["Invalid_Quantity"] == 1
    assert summary["Invalid_UnitPrice"] == 1
    assert summary["Total_Revenue"] == 30.6


def test_cleaned_parquet_outputs_comply_with_mandatory_rules():
    assert CLEANED_DATA_PATH.exists(), "Thiếu cleaned_retail.parquet"
    assert CLEANED_CUSTOMER_DATA_PATH.exists(), "Thiếu cleaned_customer_retail.parquet"

    df_all = load_retail_data()
    df_cust = pd.read_parquet(CLEANED_CUSTOMER_DATA_PATH)

    # 1. Không còn hóa đơn hủy C, số lượng/đơn giá không hợp lệ hoặc mã phí nội bộ
    assert not df_all["InvoiceNo"].astype(str).str.startswith("C").any()
    assert (df_all["Quantity"] > 0).all()
    assert (df_all["UnitPrice"] > 0).all()
    assert not df_all["StockCode"].astype(str).str.upper().str.strip().isin(EXCLUDED_STOCK_CODES).any()

    # 2. cleaned_retail giữ giao dịch thiếu CustomerID; cleaned_customer_retail chỉ giữ dòng có CustomerID
    assert len(df_all) > len(df_cust)
    assert df_all["CustomerID"].isna().sum() > 0
    assert df_cust["CustomerID"].isna().sum() == 0

    # 3. CustomerID chuẩn hóa chuỗi sạch, không còn đuôi '.0'
    assert not df_cust["CustomerID"].astype(str).str.endswith(".0").any()


def test_analytics_handles_empty_filtered_dataframe_safely():
    empty_df = pd.DataFrame(
        columns=[
            "InvoiceNo",
            "StockCode",
            "Description",
            "Quantity",
            "InvoiceDate",
            "UnitPrice",
            "CustomerID",
            "Country",
            "Revenue",
        ]
    )
    filtered = filter_retail_data(empty_df, countries=["Vietnam"])
    kpis = get_dashboard_kpis(filtered)
    pareto_df, pareto_summary = get_product_pareto(filtered)

    assert kpis["total_revenue"] == 0
    assert kpis["total_invoices"] == 0
    assert pareto_df.empty
    assert pareto_summary["total_products"] == 0
