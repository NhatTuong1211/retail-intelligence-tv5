"""TV3 · Trang 3 sử dụng thành phần chung của TV5."""
import streamlit as st
import pandas as pd
from components.ui import title, cards, fmt, pct, tabs, panel, table, note, reset
from services.store import csv, metadata
from src.recommendation import recommend_products, evaluate_single_invoice

m = metadata()
rules = csv("association_rules")
catalog = csv("product_catalog")
labels = catalog.set_index("StockCode").DisplayLabel.to_dict()
strategy = m["selected_hyperparameters"]["ranking_strategy"]
standard = m["top_n"]
n = st.sidebar.slider("Số gợi ý (Top-N)", 1, 15, standard, key="number_recs")
reset("number_recs", "basket", "saved_cart")
incoming = st.session_state.pop("pending_basket", None)
if incoming is not None:
    st.session_state.basket = [i for i in incoming if i in labels]
if "basket" not in st.session_state and "saved_cart" in st.session_state:
    st.session_state.basket = st.session_state.saved_cart
if "basket" not in st.session_state:
    st.session_state.basket = [i for i in ["22697", "22699"] if i in labels]
title(
    "Gợi ý sản phẩm mua kèm",
    "Chọn sản phẩm để xem gợi ý hoặc kiểm tra mô hình trên một hóa đơn thật.",
)
metrics = st.container()
a, b = tabs(
    "Gợi ý theo giỏ hàng|Kiểm thử trên hóa đơn thật",
    "product_tab",
    "Gợi ý theo giỏ hàng" if incoming else None,
)
if a.open:
    with a:
        l, r = st.columns([1, 2])
        with l, panel("cart"):
            st.subheader("Giỏ hàng hiện tại")
            basket = st.multiselect(
                "Tìm theo tên hoặc mã sản phẩm",
                list(labels),
                format_func=labels.get,
                key="basket",
                placeholder="Tìm sản phẩm…",
            )
            st.caption(
                "Gợi ý cập nhật khi giỏ thay đổi. Sản phẩm đã chọn được loại khỏi kết quả."
            )
            st.button(
                "Xóa giỏ hàng",
                on_click=lambda: st.session_state.update(basket=[]),
                width="stretch",
            )
        st.session_state.saved_cart = basket
        rec = recommend_products(basket, rules, catalog, n, ranking_strategy=strategy)
        with r, panel("suggestions"):
            st.subheader(f"{len(rec)} sản phẩm gợi ý")
            if rec.empty:
                st.info(
                    "Không có luật phù hợp. Hãy thử giỏ hàng khác."
                    if basket
                    else "Chọn sản phẩm để bắt đầu."
                )
            else:
                st.caption(f"Xếp hạng theo điểm {strategy} · {m['algorithm']}")
                t = rec[["DisplayLabel", "support", "confidence", "lift"]].copy()
                t["support"] = t.support.map(lambda v: pct(v * 100))
                t["confidence"] *= 100
                table(
                    t,
                    column_config={
                        "DisplayLabel": st.column_config.TextColumn(
                            "Sản phẩm", width="large"
                        ),
                        "support": "Support",
                        "confidence": st.column_config.ProgressColumn(
                            "Confidence", min_value=0, max_value=100, format="%.2f%%"
                        ),
                        "lift": st.column_config.NumberColumn("Lift", format="%.2f"),
                    },
                )
                best = rec.iloc[0]
                note(
                    f"Luật gợi ý {best.StockCode} từ {best.matched_antecedents} có độ tin cậy {pct(best.confidence * 100)} trên dữ liệu huấn luyện."
                )
                with st.expander("Điều kiện và chi tiết từng luật"):
                    table(rec)
else:
    with b:
        ev = csv("recommendation_evaluation")
        ev = ev[ev.DatasetSplit == "test"]
        left, right = st.columns(2)
        mode = left.selectbox(
            f"Lọc theo kết quả đã lưu tại Top {standard}", ["Tất cả", "Trúng", "Trượt"]
        )
        pool = ev if mode == "Tất cả" else ev[ev.ModelHit == int(mode == "Trúng")]
        inv = right.selectbox("Hóa đơn Test", pool.InvoiceNo.tolist())
        if not inv:
            st.info("Không có hóa đơn phù hợp.")
            st.stop()
        result = evaluate_single_invoice(
            inv, ev, rules, csv("popular_items"), catalog, n, ranking_strategy=strategy
        )
        basket = result["ObservedBasket"]
        rec = result["RecommendedTopNDetail"]
        note("Sản phẩm bị ẩn · " + result["HiddenProductDisplayLabel"])
        with st.expander("Giỏ hàng quan sát"):
            table(pd.DataFrame(result["ObservedBasketDetail"]))
        for col, label, hit, t in zip(
            st.columns(2),
            ["Luật kết hợp", "Baseline bán chạy"],
            ["ModelHit", "BaselineHit"],
            [rec, result["BaselineTopNDetail"]],
        ):
            with col, panel(hit):
                st.subheader(f"{label} · {'Trúng' if result[hit] else 'Trượt'}")
                if t.empty:
                    st.info("Không có gợi ý phù hợp.")
                else:
                    table(t)
test = m["evaluation_metrics"]["test"]
with metrics:
    cards(
        ("Sản phẩm trong giỏ", len(basket), "Mã sản phẩm riêng biệt"),
        ("Gợi ý tìm được", len(rec), f"Tối đa {n} sản phẩm"),
        ("Luật kết hợp", fmt(len(rules)), m["algorithm"]),
        (
            f"Hit Rate@{standard}",
            pct(test["model_hit_rate"] * 100),
            fmt(test["eligible_invoices"]) + " hóa đơn Test",
        ),
    )
