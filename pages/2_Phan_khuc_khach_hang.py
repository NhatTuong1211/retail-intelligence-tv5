"""TV2 · Trang 2 sử dụng thành phần chung của TV5."""
import streamlit as st
import plotly.express as px
import pandas as pd
from components.ui import (
    COLORS,
    BLUE,
    title,
    cards,
    fmt,
    pct,
    money,
    chip,
    panel,
    chart,
    table,
    tabs,
    reset,
    clusters,
)
from services.store import csv, reference
from src.business_strategy import normalize_customer_id

profiles = csv("segment_profiles").sort_values("RevenuePct", ascending=False)
segments = csv("customer_segments")
n = segments.ClusterID.nunique()
score = csv("cluster_evaluation").set_index("K").loc[n, "Silhouette"]
chosen = st.sidebar.multiselect(
    "Phân khúc",
    profiles.SegmentName.tolist(),
    placeholder="Tất cả phân khúc",
    key="segments",
)
reset("segments")
p = profiles[profiles.SegmentName.isin(chosen)] if chosen else profiles
s = segments[segments.SegmentName.isin(p.SegmentName)]
p = p.copy()
p["Nhóm"] = p.SegmentName.str.replace("Khách hàng ", "", regex=False).str.capitalize()
leader = p.iloc[0]
title(
    "Phân khúc khách hàng",
    f"{leader.SegmentName} chiếm {pct(leader.CustomerPct)} số khách và đóng góp {pct(leader.RevenuePct)} doanh thu có mã khách.",
)
cards(
    ("Khách hàng", fmt(len(s)), "Có mã định danh"),
    ("Doanh thu", money(s.Monetary.sum()), fmt(s.Frequency.sum()) + " lượt mua"),
    ("Phân khúc", fmt(len(p)), f"Mô hình K-Means · K = {n}"),
    ("Silhouette", fmt(score, 4), f"Mốc RFM · {reference()}"),
)
a, b, c, d = tabs(
    "Tổng quan|RFM & phân vị|Đánh giá K-Means|Tra cứu khách hàng", "segment_tab"
)
if a.open:
    with a:
        l, r = st.columns(2)
        with l, panel("donut"):
            st.subheader("Số khách hàng theo phân khúc")
            fig = px.pie(
                p,
                values="CustomerCount",
                names="Nhóm",
                color="SegmentName",
                color_discrete_map=COLORS,
                hole=0.71,
            )
            fig.update_traces(
                sort=False,
                textinfo="none",
                marker_line_width=2,
                marker_line_color="white",
            )
            fig.add_annotation(
                text=f"<b>{fmt(len(s))}</b><br>khách hàng",
                showarrow=False,
                font_size=18,
            )
            chart(fig, 225)
        with r, panel("shares"):
            st.subheader("Tỷ trọng doanh thu")
            st.caption("Trên toàn bộ giao dịch có mã khách hàng")
            for row in p.itertuples():
                st.html(
                    f'<div style="display:flex;justify-content:space-between">{row.SegmentName}<b>{pct(row.RevenuePct)}</b></div><div style="background:#edf1f6;border-radius:6px;margin-top:7px"><div style="background:{COLORS.get(row.SegmentName, BLUE)};height:11px;border-radius:6px;width:{row.RevenuePct}%"></div></div>'
                )
        with panel("profiles"):
            st.subheader("So sánh hiệu quả từng phân khúc")
            t = p[
                [
                    "SegmentName",
                    "CustomerCount",
                    "CustomerPct",
                    "TotalRevenue",
                    "RevenuePct",
                    "AvgOrderValue",
                ]
            ].copy()
            for k in ["CustomerPct", "RevenuePct"]:
                t[k] = t[k].map(pct)
            for k in ["TotalRevenue", "AvgOrderValue"]:
                t[k] = t[k].map(lambda x: money(x, 2))
            t.columns = [
                "Phân khúc",
                "Khách hàng",
                "Tỷ lệ khách",
                "Doanh thu",
                "Tỷ trọng DT",
                "Đơn trung bình",
            ]
            table(t)
if b.open:
    with b:
        st.subheader("Trung bình và trung vị RFM")
        st.caption(
            f"Monetary trung bình {money(s.Monetary.mean(), 2)} · Frequency trung bình {fmt(s.Frequency.mean(), 2)} hóa đơn"
        )
        for col, key in zip(st.columns(3), ["Recency", "Frequency", "Monetary"]):
            with col, panel(key):
                st.subheader(key + " trung vị")
                fig = px.bar(
                    p,
                    x="Nhóm",
                    y=key + "_Median",
                    color="SegmentName",
                    color_discrete_map=COLORS,
                )
                fig.update_layout(showlegend=False)
                chart(fig, key=key)
        table(p[["SegmentName"] + [k for k in p if k.endswith(("_Mean", "_Median"))]])
        q = s[["CustomerID", "SegmentName"]].merge(
            csv("customer_rfm_quantile"), on="CustomerID"
        )
        st.subheader("So sánh K-Means và phân vị RFM")
        dist = (
            q.QuantileSegment.value_counts()
            .rename_axis("Nhóm phân vị")
            .reset_index(name="Số khách")
        )
        dist["Tỷ lệ"] = dist["Số khách"].map(lambda v: pct(v * 100 / len(q)))
        chart(
            px.bar(
                dist,
                x="Nhóm phân vị",
                y="Số khách",
                text="Tỷ lệ",
                color_discrete_sequence=[BLUE],
            )
        )
        table(pd.crosstab(q.SegmentName, q.QuantileSegment).reset_index())
        with st.expander("Điểm RFM từng khách hàng"):
            table(q)
if c.open:
    with c:
        clusters()
if d.open:
    with d:
        cid = normalize_customer_id(
            st.text_input("Tra cứu CustomerID trên toàn bộ dữ liệu", "12347")
        )
        result = segments[segments.CustomerID == cid]
        if result.empty:
            st.warning("Không tìm thấy CustomerID trong dữ liệu phân khúc.")
        else:
            rec = result.iloc[0]
            chip(rec.SegmentName)
            table(result)
            quantile = csv("customer_rfm_quantile").set_index("CustomerID")
            if cid in quantile.index:
                st.write("Phân vị RFM · " + quantile.loc[cid, "QuantileSegment"])
            with st.expander("Đặc điểm nhóm"):
                table(profiles[profiles.ClusterID == rec.ClusterID])
            if st.button("Hồ sơ khách hàng", type="primary"):
                st.session_state.pending_customer = cid
                st.switch_page("pages/4_Chien_luoc_kinh_doanh.py")
        st.subheader("Danh sách theo bộ lọc")
        table(s)
