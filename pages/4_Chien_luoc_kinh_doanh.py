"""TV4 · Trang 4 sử dụng thành phần chung của TV5."""
import streamlit as st
import plotly.express as px
from components.ui import (
    title,
    cards,
    fmt,
    pct,
    money,
    chip,
    panel,
    table,
    tabs,
    reset,
    chart,
)
from services.store import csv, customers, reference, read
from src.config import TABLES_DIR
from src.business_strategy import (
    get_segment_strategy,
    get_customer_360_profile,
    export_campaign_plan,
    campaign_plan_to_csv_bytes,
)


def show_items(d):
    if d.empty:
        st.info("Chưa có sản phẩm phù hợp.")
        return
    table(
        d[["StockCode", "Description"]].rename(
            columns={"StockCode": "Mã SP", "Description": "Tên sản phẩm"}
        )
    )
    with st.expander("Chi tiết sản phẩm"):
        table(d)


def care(info):
    st.write(info.get("BusinessGoal", ""))
    st.write(info.get("CareActions", ""))
    if info.get("EvidenceRFM"):
        st.caption(info["EvidenceRFM"])


title(
    "Chiến lược kinh doanh",
    "Chọn phân khúc để xem hành động chăm sóc và sản phẩm bán kèm phù hợp.",
)
metrics = st.container()
incoming = st.session_state.pop("pending_customer", None)
if incoming:
    st.session_state.profile_id = incoming
a, b, c = tabs(
    "Chiến lược phân khúc|Hồ sơ khách hàng|Chiến dịch ưu tiên & xuất CSV",
    "strategy_tab",
    "Hồ sơ khách hàng" if incoming else None,
)
profiles = csv("segment_profiles")
if a.open:
    with a:
        group = st.sidebar.selectbox(
            "Phân khúc đang xem", profiles.SegmentName.tolist(), key="strategy_group"
        )
        reset("strategy_group")
        p = profiles[profiles.SegmentName == group].iloc[0]
        result = get_segment_strategy(
            int(p.ClusterID),
            csv("business_strategy"),
            profiles,
            customers(),
            csv("association_rules"),
            csv("product_catalog"),
        )
        if not result:
            st.warning("Chưa có chiến lược cho phân khúc này.")
            st.stop()
        with metrics:
            cards(
                ("Khách hàng", fmt(p.CustomerCount), group),
                (
                    "Tỷ lệ khách hàng",
                    pct(p.CustomerPct),
                    f"Trong {fmt(profiles.CustomerCount.sum())} khách",
                ),
                ("Tỷ trọng doanh thu", pct(p.RevenuePct), "Trên doanh thu có mã khách"),
                (
                    "Giá trị đơn trung bình",
                    money(p.AvgOrderValue, 2),
                    "Trong phân khúc đã chọn",
                ),
            )
        l, r = st.columns(2)
        with l, panel("rfm"):
            st.subheader("Đặc điểm RFM")
            chip(group)
            for col, k, v in zip(
                st.columns(3),
                ["Recency", "Frequency", "Monetary"],
                [
                    fmt(p.Recency_Median) + " ngày",
                    fmt(p.Frequency_Median) + " đơn",
                    money(p.Monetary_Median, 2),
                ],
            ):
                col.caption(k)
                col.markdown("**" + v + "**")
            st.caption("Trung vị · Ngày tham chiếu " + reference())
        with r, panel("care"):
            st.subheader("Chiến lược chăm sóc")
            care(result["strategy"])
        l, r = st.columns(2)
        with l, panel("rep"):
            st.subheader("Giỏ hàng đại diện")
            st.caption(result["basket_note"])
            show_items(result["representative_basket"])
            if st.button("Thử giỏ này ở Trang 3", type="primary"):
                st.session_state.pending_basket = result[
                    "representative_basket"
                ].StockCode.tolist()
                st.switch_page("pages/3_Goi_y_san_pham.py")
        with r, panel("cross"):
            st.subheader("Sản phẩm bán kèm")
            st.caption("Gợi ý từ luật kết hợp dựa trên giỏ hàng đại diện")
            show_items(result["recommendations"])
        with st.expander("So sánh các phân khúc"):
            table(profiles)
            chart(
                px.bar(
                    profiles,
                    x="SegmentName",
                    y=["CustomerPct", "RevenuePct"],
                    barmode="group",
                    labels={"value": "%"},
                )
            )
elif b.open:
    with b:
        st.sidebar.caption("Hồ sơ tra cứu trên toàn bộ khách hàng.")
        if "profile_id" not in st.session_state:
            st.session_state.profile_id = st.query_params.get("customer_id", "12347")
        cid = st.text_input("Nhập CustomerID", key="profile_id")
        result = get_customer_360_profile(
            cid,
            customers(),
            csv("customer_segments"),
            csv("business_strategy"),
            csv("association_rules"),
            csv("product_catalog"),
        )
        if not result:
            st.warning("Không tìm thấy CustomerID. Vui lòng kiểm tra mã khách hàng.")
            st.stop()
        rf = result["rfm"]
        seg = result["segment"]
        with metrics:
            cards(
                ("Recency", fmt(rf["Recency"]) + " ngày", "Mốc " + reference()),
                ("Frequency", fmt(rf["Frequency"]), "Hóa đơn riêng biệt"),
                ("Monetary", money(rf["Monetary"], 2), "Doanh thu của khách"),
                ("Cụm", seg["ClusterID"], seg["SegmentName"]),
            )
        chip(seg["SegmentName"])
        with panel("personal"):
            choice = st.radio(
                "Nội dung hồ sơ",
                [
                    "Sản phẩm thường mua",
                    "Hóa đơn gần nhất",
                    "Gợi ý cá nhân",
                    "Chiến lược chăm sóc",
                ],
                horizontal=True,
                label_visibility="collapsed",
            )
            if choice == "Sản phẩm thường mua":
                table(result["frequent_products"])
            elif choice == "Hóa đơn gần nhất":
                inv = result["latest_invoice"]
                if inv:
                    st.write(f"Hóa đơn {inv['invoice_no']} · {inv['invoice_date']}")
                    table(inv["items"])
                else:
                    st.info("Chưa có hóa đơn.")
            elif choice == "Gợi ý cá nhân":
                st.caption("Chỉ dùng sản phẩm trong hóa đơn gần nhất.")
                show_items(result["personalized_recommendations"])
            else:
                care(result["strategy"] or {})
else:
    with c:
        priority = csv("priority_customers")
        groups = st.sidebar.multiselect(
            "Phân khúc",
            profiles.SegmentName.tolist(),
            key="campaign_segment",
            placeholder="Tất cả phân khúc",
        )
        levels = st.sidebar.multiselect(
            "Mức ưu tiên",
            priority.PriorityGroup.unique().tolist(),
            key="campaign_level",
            placeholder="Tất cả mức",
        )
        reset("campaign_segment", "campaign_level")
        plan = export_campaign_plan(priority, groups)
        if levels:
            plan = plan[plan.PriorityGroup.isin(levels)]
        if plan.empty:
            st.info("Không có khách hàng phù hợp.")
            st.stop()
        with metrics:
            cards(
                ("Khách hàng ưu tiên", fmt(len(plan)), "Theo bộ lọc"),
                (
                    "Cần chăm sóc lại",
                    fmt(plan.PriorityGroup.str.startswith("Nhóm B").sum()),
                    "Nhóm B",
                ),
                ("Doanh thu", money(plan.Monetary.sum(), 2), "Khách hàng đang chọn"),
                (
                    "Recency trung bình",
                    fmt(plan.Recency.mean()) + " ngày",
                    "Mốc " + reference(),
                ),
            )
        with panel("campaign"):
            st.subheader("Kế hoạch chăm sóc khách hàng")
            table(plan)
            st.download_button(
                "Tải kế hoạch CSV",
                campaign_plan_to_csv_bytes(plan),
                "ke_hoach_chien_dich.csv",
                "text/csv",
                icon=":material/download:",
            )
        with st.expander("Cơ sở lựa chọn ngưỡng và độ nhạy"):
            table(csv("strategy_evaluation"))
            if (TABLES_DIR / "rq4_k_sensitivity.csv").exists():
                table(read("rq4_k_sensitivity.csv", TABLES_DIR))
            chart(
                px.histogram(
                    plan,
                    x="SegmentName",
                    color="PriorityGroup",
                    barmode="group",
                    color_discrete_sequence=["#243B53", "#6F97C2"],
                )
            )
