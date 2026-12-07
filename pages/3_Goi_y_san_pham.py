"""
pages/3_Goi_y_san_pham.py
Trang 3: Hệ thống Gợi ý sản phẩm mua kèm (Tính năng A) & Đánh giá trên hóa đơn Test thật (Tính năng B).
"""

from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import src.config as _cfg

    PROCESSED_DIR = Path(
        getattr(
            _cfg,
            "PROCESSED_DIR",
            getattr(
                _cfg,
                "DATA_PROCESSED_DIR",
                getattr(_cfg, "PROCESSED_DATA_DIR", PROJECT_ROOT / "data" / "processed"),
            ),
        )
    )
    MODELS_DIR = Path(getattr(_cfg, "MODELS_DIR", getattr(_cfg, "MODEL_DIR", PROJECT_ROOT / "models")))
except ImportError:
    PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
    MODELS_DIR = PROJECT_ROOT / "models"

from src.recommendation import (
    compile_rules_for_fast_lookup,
    evaluate_single_invoice,
    recommend_products,
)

_DATAFRAME_SUPPORTS_WIDTH = "width" in inspect.signature(st.dataframe).parameters


def _render_dataframe(df: pd.DataFrame, hide_index: bool = True) -> None:
    """Hiển thị DataFrame tương thích cả Streamlit mới (width='stretch') và cũ."""
    if _DATAFRAME_SUPPORTS_WIDTH:
        st.dataframe(df, width="stretch", hide_index=hide_index)
    else:
        st.dataframe(df, use_container_width=True, hide_index=hide_index)


@st.cache_data(show_spinner=False)
def _load_tv3_artifacts(
    processed_dir_str: str,
    models_dir_str: str,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict[str, Any], Dict[str, str]]:
    """Nạp từng tệp artifact độc lập; trả về danh sách tệp thiếu thay vì dừng cả trang."""
    p_dir = Path(processed_dir_str)
    m_dir = Path(models_dir_str)

    file_map = {
        "catalog": p_dir / "product_catalog.csv",
        "rules": p_dir / "association_rules.csv",
        "popular": p_dir / "popular_items.csv",
        "eval": p_dir / "recommendation_evaluation.csv",
    }
    missing_files = {k: str(p) for k, p in file_map.items() if not p.exists()}

    catalog_df = (
        pd.read_csv(file_map["catalog"], dtype={"StockCode": str})
        if "catalog" not in missing_files
        else pd.DataFrame()
    )
    rules_df = pd.read_csv(file_map["rules"]) if "rules" not in missing_files else pd.DataFrame()
    popular_df = (
        pd.read_csv(file_map["popular"], dtype={"StockCode": str})
        if "popular" not in missing_files
        else pd.DataFrame()
    )

    if "eval" not in missing_files:
        eval_df = pd.read_csv(file_map["eval"], dtype={"InvoiceNo": str, "HiddenProduct": str})
        if "DatasetSplit" in eval_df.columns:
            test_eval_df = (
                eval_df[eval_df["DatasetSplit"].astype(str).str.lower() == "test"]
                .copy()
                .reset_index(drop=True)
            )
        else:
            test_eval_df = eval_df.copy().reset_index(drop=True)
    else:
        test_eval_df = pd.DataFrame()

    meta: Dict[str, Any] = {}
    meta_path = m_dir / "association_rules_meta.json"
    if meta_path.exists():
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

    return catalog_df, rules_df, popular_df, test_eval_df, meta, missing_files


def render_page() -> None:
    """Hàm dựng giao diện chính cho Trang 3 (dùng chung cho chạy độc lập và app.py)."""
    st.title("🛒 Gợi ý Sản phẩm Mua kèm & Đánh giá Luật kết hợp")
    st.caption("Khai phá luật kết hợp FP-Growth trên dữ liệu UCI Online Retail (RQ3 - Tính năng A & B)")

    catalog_df, rules_df, popular_df, test_eval_df, meta, missing_files = _load_tv3_artifacts(
        str(PROCESSED_DIR), str(MODELS_DIR)
    )

    if not rules_df.empty:
        compile_rules_for_fast_lookup(rules_df)

    hp = meta.get("selected_hyperparameters", {})
    selected_strategy = hp.get("ranking_strategy", "composite")
    default_top_n = int(meta.get("top_n", 5))
    test_metrics = meta.get("evaluation_metrics", {}).get("test", {})

    # Hiển thị chỉ số tổng quan của mô hình
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Số luật kết hợp", f"{len(rules_df):,}")
    col2.metric("Chiến lược xếp hạng", selected_strategy)
    if test_metrics:
        col3.metric(
            f"Model Hit Rate@{default_top_n} (Test)",
            f"{test_metrics.get('model_hit_rate', 0.0) * 100:.2f}%",
        )
        col4.metric(
            f"Baseline Hit Rate@{default_top_n} (Test)",
            f"{test_metrics.get('baseline_hit_rate', 0.0) * 100:.2f}%",
        )
    else:
        col3.metric("Danh mục sản phẩm", f"{len(catalog_df):,}")
        col4.metric("Hóa đơn Test", f"{len(test_eval_df):,}")

    st.divider()

    tab_a, tab_b = st.tabs(
        [
            "Tính năng A: Gợi ý theo giỏ hàng",
            "Tính năng B: Kiểm thử trên hóa đơn Test thật",
        ]
    )

    # ==========================================================================
    # TÍNH NĂNG A: CHỌN GIỎ HÀNG -> GỢI Ý TOP-N SẢN PHẨM MUA KÈM
    # ==========================================================================
    with tab_a:
        st.subheader("Gợi ý sản phẩm mua kèm từ giỏ hàng hiện tại")
        missing_tab_a = [missing_files[k] for k in ("catalog", "rules") if k in missing_files]
        if missing_tab_a:
            st.error("Thiếu tệp dữ liệu cho Tính năng A:\n- " + "\n- ".join(missing_tab_a))
            st.info("Vui lòng chạy `notebooks/04_association_rules.ipynb` để sinh đầy đủ tệp artifact.")
        else:
            options = catalog_df["DisplayLabel"].dropna().tolist()
            label_to_code = dict(zip(catalog_df["DisplayLabel"], catalog_df["StockCode"]))

            # Chọn sẵn sản phẩm ở vế trái của luật đầu tiên để có kết quả ngay khi mở trang
            default_labels = []
            if not rules_df.empty:
                try:
                    first_ant = json.loads(str(rules_df.iloc[0]["antecedents"]))
                    code_to_label = dict(zip(catalog_df["StockCode"], catalog_df["DisplayLabel"]))
                    default_labels = [code_to_label[c] for c in first_ant if c in code_to_label]
                except Exception:
                    default_labels = options[:2]

            c_left, c_right = st.columns([4, 1])
            with c_left:
                selected_labels = st.multiselect(
                    "Chọn các sản phẩm đang có trong giỏ hàng:",
                    options=options,
                    default=default_labels,
                    placeholder="Tìm theo mã StockCode hoặc tên sản phẩm...",
                )
            with c_right:
                top_n_a = st.slider("Số lượng gợi ý (Top-N)", min_value=1, max_value=15, value=default_top_n)

            selected_codes = [label_to_code[lbl] for lbl in selected_labels if lbl in label_to_code]

            if not selected_codes:
                st.info("Hãy chọn ít nhất 1 sản phẩm trong giỏ hàng để xem gợi ý mua kèm.")
            else:
                rec_df = recommend_products(
                    basket_codes=selected_codes,
                    rules_df=rules_df,
                    catalog_df=catalog_df,
                    top_n=top_n_a,
                    ranking_strategy=selected_strategy,
                )
                if rec_df.empty:
                    st.warning(
                        "Không có luật kết hợp nào thỏa ngưỡng cho tổ hợp sản phẩm hiện tại. "
                        "Hãy thử thêm sản phẩm khác vào giỏ."
                    )
                else:
                    st.success(f"Tìm thấy **{len(rec_df)}** sản phẩm gợi ý mua kèm phù hợp:")
                    display_df = rec_df[
                        ["StockCode", "Description", "support", "confidence", "lift", "matched_antecedents"]
                    ].copy()
                    display_df["support"] = (display_df["support"] * 100).round(2).astype(str) + "%"
                    display_df["confidence"] = (display_df["confidence"] * 100).round(2).astype(str) + "%"
                    display_df["lift"] = display_df["lift"].round(2)
                    display_df.columns = [
                        "Mã SP",
                        "Tên sản phẩm",
                        "Support",
                        "Confidence",
                        "Lift",
                        "Kích hoạt từ mã trong giỏ",
                    ]
                    _render_dataframe(display_df, hide_index=True)

    # ==========================================================================
    # TÍNH NĂNG B: ĐÁNH GIÁ TRÊN HÓA ĐƠN TEST THẬT (MÔ HÌNH VS BASELINE)
    # ==========================================================================
    with tab_b:
        st.subheader("Đối chiếu dự đoán trên hóa đơn Test cố định")
        missing_tab_b = [
            missing_files[k] for k in ("catalog", "rules", "popular", "eval") if k in missing_files
        ]
        if missing_tab_b:
            st.error("Thiếu tệp dữ liệu cho Tính năng B:\n- " + "\n- ".join(missing_tab_b))
            st.info("Vui lòng chạy `notebooks/04_association_rules.ipynb` để sinh đầy đủ tệp artifact.")
            return

        if test_eval_df.empty:
            st.warning("Tập đánh giá Test hiện đang rỗng.")
            return

        f1, f2, f3 = st.columns([2, 3, 1])
        with f1:
            filter_mode = st.selectbox(
                "Lọc nhóm hóa đơn Test:",
                ["Tất cả hóa đơn Test", "Mô hình đoán trúng (ModelHit = 1)", "Mô hình đoán trượt (ModelHit = 0)"],
            )
        filtered_df = test_eval_df.copy()
        if "ModelHit = 1" in filter_mode and "ModelHit" in filtered_df.columns:
            filtered_df = filtered_df[filtered_df["ModelHit"] == 1]
        elif "ModelHit = 0" in filter_mode and "ModelHit" in filtered_df.columns:
            filtered_df = filtered_df[filtered_df["ModelHit"] == 0]

        invoice_list = filtered_df["InvoiceNo"].astype(str).tolist()
        if not invoice_list:
            st.info("Không có hóa đơn nào thuộc bộ lọc đã chọn.")
            return

        with f2:
            selected_invoice = st.selectbox(
                f"Chọn mã hóa đơn Test ({len(invoice_list):,} hóa đơn):",
                options=invoice_list,
                index=0,
            )
        with f3:
            top_n_b = st.number_input("Top-N", min_value=1, max_value=15, value=default_top_n, step=1)

        if int(top_n_b) != default_top_n:
            st.caption(
                f"Lưu ý: Bộ lọc `ModelHit` phân nhóm theo kết quả đánh giá chuẩn tại **N = {default_top_n}**. "
                f"Khi đổi sang **Top-{int(top_n_b)}**, trạng thái HIT/MISS thực tế bên dưới được tính lại động theo N mới."
            )
        else:
            st.caption(
                f"Ghi chú: Bộ lọc `ModelHit` sử dụng kết quả đánh giá chuẩn đã lưu tại **N = {default_top_n}**."
            )

        try:
            eval_result = evaluate_single_invoice(
                invoice_no=selected_invoice,
                test_baskets_df=test_eval_df,
                rules_df=rules_df,
                popular_items=popular_df,
                catalog_df=catalog_df,
                top_n=int(top_n_b),
                ranking_strategy=selected_strategy,
            )
        except Exception as exc:
            st.error(f"Không thể đánh giá hóa đơn `{selected_invoice}`: {exc}")
            return

        st.markdown(
            f"**Sản phẩm mục tiêu bị ẩn (`HiddenProduct`):** "
            f"`{eval_result['HiddenProductDisplayLabel']}`"
        )

        with st.expander(
            f"Xem giỏ hàng đầu vào ({len(eval_result['ObservedBasket'])} sản phẩm đã biết)",
            expanded=True,
        ):
            obs_df = pd.DataFrame(eval_result["ObservedBasketDetail"])
            _render_dataframe(obs_df[["StockCode", "Description"]], hide_index=True)

        m_col, b_col = st.columns(2)
        with m_col:
            hit_badge = "✅ HIT (Đoán trúng)" if eval_result["ModelHit"] == 1 else "❌ MISS (Đoán trượt)"
            st.markdown(f"#### Mô hình Luật kết hợp — {hit_badge}")
            rec_detail = eval_result["RecommendedTopNDetail"]
            if rec_detail.empty:
                st.warning("Không có luật phù hợp cho giỏ hàng này.")
            else:
                show_m = rec_detail[["StockCode", "Description", "confidence", "lift"]].copy()
                show_m["confidence"] = (show_m["confidence"] * 100).round(2).astype(str) + "%"
                show_m["lift"] = show_m["lift"].round(2)
                _render_dataframe(show_m, hide_index=True)

        with b_col:
            base_badge = "✅ HIT (Đoán trúng)" if eval_result["BaselineHit"] == 1 else "❌ MISS (Đoán trượt)"
            st.markdown(f"#### Baseline Bán chạy nhất — {base_badge}")
            base_detail = eval_result["BaselineTopNDetail"]
            if base_detail.empty:
                st.warning("Không có dữ liệu Baseline.")
            else:
                _render_dataframe(base_detail[["Rank", "StockCode", "Description"]], hide_index=True)


if __name__ == "__main__":
    try:
        st.set_page_config(
            page_title="Gợi ý sản phẩm & Đánh giá Luật kết hợp",
            page_icon="🛒",
            layout="wide",
        )
    except Exception:
        pass
    render_page()