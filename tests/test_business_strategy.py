"""
tests/test_business_strategy.py
Kiểm thử chiến lược phân khúc, Hồ sơ khách hàng 360° và xuất CSV chiến dịch (TV4).
"""

import pandas as pd
import pytest

from src.business_strategy import (
    CAMPAIGN_REQUIRED_COLS,
    campaign_plan_to_csv_bytes,
    export_campaign_plan,
    get_customer_360_profile,
    get_segment_strategy,
    normalize_customer_id,
)


def _mock_tv4_bundle():
    catalog = pd.DataFrame(
        [
            {"StockCode": "A1", "Description": "PROD A1", "DisplayLabel": "A1 - PROD A1"},
            {"StockCode": "B2", "Description": "PROD B2", "DisplayLabel": "B2 - PROD B2"},
            {"StockCode": "C3", "Description": "PROD C3", "DisplayLabel": "C3 - PROD C3"},
        ]
    )
    # Luật chỉ kích hoạt từ B2 -> C3 (không kích hoạt từ A1)
    rules = pd.DataFrame(
        [
            {
                "antecedents": '["B2"]',
                "consequents": '["C3"]',
                "support": 0.05,
                "confidence": 0.6,
                "lift": 8.0,
            }
        ]
    )
    segments = pd.DataFrame(
        [
            {
                "CustomerID": "12347",
                "Recency": 3,
                "Frequency": 2,
                "Monetary": 500.0,
                "ClusterID": 0,
                "SegmentName": "Khách hàng giá trị cao",
            }
        ]
    )
    strategy = pd.DataFrame(
        [
            {
                "ClusterID": 0,
                "SegmentName": "Khách hàng giá trị cao",
                "BusinessGoal": "Giữ chân VIP",
                "CareActions": "Ưu đãi VIP",
            }
        ]
    )
    profile = pd.DataFrame(
        [
            {
                "ClusterID": 0,
                "SegmentName": "Khách hàng giá trị cao",
                "CustomerCount": 1,
                "CustomerPct": 100.0,
                "RevenuePct": 100.0,
                "AvgOrderValue": 250.0,
                "Recency_Mean": 3.0,
                "Recency_Median": 3.0,
                "Frequency_Mean": 2.0,
                "Frequency_Median": 2.0,
                "Monetary_Mean": 500.0,
                "Monetary_Median": 500.0,
            }
        ]
    )
    # Khách 12347 có hóa đơn cũ mua B2 và hóa đơn GẦN NHẤT chỉ mua A1
    transactions = pd.DataFrame(
        [
            {
                "InvoiceNo": "INV_OLD",
                "StockCode": "B2",
                "Quantity": 2,
                "InvoiceDate": pd.Timestamp("2011-06-01 10:00:00"),
                "UnitPrice": 100.0,
                "CustomerID": "12347",
                "Revenue": 200.0,
                "ClusterID": 0,
            },
            {
                "InvoiceNo": "INV_LATEST",
                "StockCode": "A1",
                "Quantity": 3,
                "InvoiceDate": pd.Timestamp("2011-12-07 14:00:00"),
                "UnitPrice": 100.0,
                "CustomerID": "12347",
                "Revenue": 300.0,
                "ClusterID": 0,
            },
        ]
    )
    return catalog, rules, segments, strategy, profile, transactions


def test_normalize_customer_id_strips_decimal_and_handles_missing():
    assert normalize_customer_id(17850.0) == "17850"
    assert normalize_customer_id(" 17850.0 ") == "17850"
    assert normalize_customer_id(None) is None
    assert normalize_customer_id(float("nan")) is None
    assert normalize_customer_id("   ") is None


def test_customer_360_uses_only_latest_invoice_and_handles_unknown_id():
    catalog, rules, segments, strategy, _, transactions = _mock_tv4_bundle()

    # Mã không tồn tại hoặc rỗng trả về None an toàn
    assert get_customer_360_profile("999999", transactions, segments, strategy, rules, catalog) is None
    assert get_customer_360_profile(None, transactions, segments, strategy, rules, catalog) is None

    # Mã hợp lệ (kể cả truyền dạng '12347.0'): hóa đơn gần nhất là INV_LATEST (chỉ có A1)
    # nên không được kích hoạt luật của B2 từ hóa đơn cũ INV_OLD
    res = get_customer_360_profile("12347.0", transactions, segments, strategy, rules, catalog)
    assert res is not None
    assert res["customer_id"] == "12347"
    assert res["latest_invoice"]["invoice_no"] == "INV_LATEST"
    assert res["personalized_recommendations"].empty


def test_segment_strategy_representative_basket():
    catalog, rules, _, strategy, profile, transactions = _mock_tv4_bundle()
    res = get_segment_strategy(0, strategy, profile, transactions, rules, catalog)
    assert res is not None
    assert len(res["representative_basket"]) == 2
    assert not res["recommendations"].empty
    assert res["recommendations"].iloc[0]["StockCode"] == "C3"

    # Cụm không tồn tại trả về None
    assert get_segment_strategy(99, strategy, profile, transactions, rules, catalog) is None


def test_export_campaign_plan_and_utf8_sig_encoding():
    priority_df = pd.DataFrame(
        [
            {
                "CustomerID": "12347.0",
                "Recency": 3,
                "Frequency": 7,
                "Monetary": 4310.0,
                "SegmentName": "Khách hàng giá trị cao",
                "PriorityReason": "Chi tiêu thuộc Top 25%",
                "RecommendedAction": "Chăm sóc VIP",
                "CrossSellProducts": "22699 - ROSES TEACUP",
            }
        ]
    )
    exported = export_campaign_plan(priority_df, segment_filter="Khách hàng giá trị cao")
    assert list(exported.columns[: len(CAMPAIGN_REQUIRED_COLS)]) == CAMPAIGN_REQUIRED_COLS
    assert exported.iloc[0]["CustomerID"] == "12347"

    csv_bytes = campaign_plan_to_csv_bytes(exported)
    assert csv_bytes.startswith(b"\xef\xbb\xbf")
    decoded = csv_bytes.decode("utf-8-sig")
    assert "Khách hàng giá trị cao" in decoded

    with pytest.raises(ValueError, match="thiếu các cột bắt buộc"):
        export_campaign_plan(pd.DataFrame({"CustomerID": ["12347"]}))
