"""
tests/test_recommendation.py
Kiểm thử khai phá luật kết hợp, Baseline bán chạy, Hit Rate@N và các ca biên (TV3).
"""

import pandas as pd

from src.config import PROCESSED_DIR
from src.pipeline import load_association_metadata
from src.recommendation import (
    evaluate_recommendations,
    evaluate_single_invoice,
    get_baseline_recommendations,
    recommend_products,
)


def _sample_catalog_and_rules():
    catalog = pd.DataFrame(
        [
            {"StockCode": "22697", "Description": "GREEN TEACUP", "DisplayLabel": "22697 - GREEN TEACUP"},
            {"StockCode": "22699", "Description": "ROSES TEACUP", "DisplayLabel": "22699 - ROSES TEACUP"},
            {"StockCode": "22423", "Description": "CAKESTAND", "DisplayLabel": "22423 - CAKESTAND"},
        ]
    )
    rules = pd.DataFrame(
        [
            {
                "antecedents": '["22697"]',
                "consequents": '["22699"]',
                "support": 0.03,
                "confidence": 0.75,
                "lift": 14.5,
            }
        ]
    )
    return catalog, rules


def test_recommend_products_excludes_input_basket_and_handles_no_match():
    catalog, rules = _sample_catalog_and_rules()

    # Khớp luật hợp lệ
    recs = recommend_products(["22697"], rules, catalog, top_n=5, ranking_strategy="composite")
    assert len(recs) == 1
    assert recs.iloc[0]["StockCode"] == "22699"

    # Nếu giỏ hàng đã chứa luôn sản phẩm vế phải thì không gợi ý trùng lại
    recs_already_in_basket = recommend_products(
        ["22697", "22699"], rules, catalog, top_n=5, ranking_strategy="composite"
    )
    assert recs_already_in_basket.empty

    # Mã không tồn tại hoặc không có luật phù hợp -> trả DataFrame rỗng an toàn, không lỗi
    recs_unknown = recommend_products(["INVALID_CODE"], rules, catalog, top_n=5, ranking_strategy="composite")
    assert recs_unknown.empty
    assert list(recs_unknown.columns) == [
        "StockCode",
        "Description",
        "DisplayLabel",
        "support",
        "confidence",
        "lift",
        "matched_antecedents",
    ]


def test_baseline_excludes_items_already_in_observed_basket():
    popular = pd.DataFrame({"StockCode": ["85123A", "22423", "85099B", "47566"]})
    top2 = get_baseline_recommendations(["85123A", "85099B"], popular, top_n=2)
    assert top2 == ["22423", "47566"]


def test_hit_rate_counts_no_matching_rule_as_miss_without_dropping_invoice():
    catalog, rules = _sample_catalog_and_rules()
    popular = pd.DataFrame({"StockCode": ["22423", "22699", "22697"]})

    # Hóa đơn 1 khớp luật (trúng 22699); Hóa đơn 2 không có luật nào khớp (phải tính Miss, giữ M=2)
    fixed_eval = pd.DataFrame(
        [
            {
                "InvoiceNo": "INV1",
                "HiddenProduct": "22699",
                "ObservedBasket": '["22697"]',
                "DatasetSplit": "test",
            },
            {
                "InvoiceNo": "INV2",
                "HiddenProduct": "22697",
                "ObservedBasket": '["22423"]',
                "DatasetSplit": "test",
            },
        ]
    )

    eval_df, summary = evaluate_recommendations(
        fixed_eval,
        rules_df=rules,
        popular_items=popular,
        catalog_df=catalog,
        top_n=1,
        ranking_strategy="composite",
    )
    assert len(eval_df) == 2
    assert summary["eligible_invoices"] == 2
    assert summary["model_hits"] == 1
    assert summary["model_hit_rate"] == 0.5


def test_temporal_split_and_single_invoice_evaluation_on_real_artifacts():
    meta = load_association_metadata()
    assert meta["split_boundaries"]["no_invoice_overlap"] is True
    assert meta["split_boundaries"]["strict_temporal_order"] is True

    catalog_df = pd.read_csv(PROCESSED_DIR / "product_catalog.csv", dtype={"StockCode": str})
    rules_df = pd.read_csv(PROCESSED_DIR / "association_rules.csv")
    popular_df = pd.read_csv(PROCESSED_DIR / "popular_items.csv", dtype={"StockCode": str})
    eval_df = pd.read_csv(
        PROCESSED_DIR / "recommendation_evaluation.csv",
        dtype={"InvoiceNo": str, "HiddenProduct": str},
    )
    test_eval_df = eval_df[eval_df["DatasetSplit"].str.lower() == "test"].reset_index(drop=True)

    first_invoice = str(test_eval_df.iloc[0]["InvoiceNo"])
    single = evaluate_single_invoice(
        first_invoice, test_eval_df, rules_df, popular_df, catalog_df, top_n=5
    )
    assert single["InvoiceNo"] == first_invoice
    assert single["HiddenProduct"] not in single["ObservedBasket"]
    assert single["ModelHit"] in (0, 1)
    assert single["BaselineHit"] in (0, 1)
