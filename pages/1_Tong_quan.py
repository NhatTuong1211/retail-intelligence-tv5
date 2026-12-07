"""TV1 · Trang 1 sử dụng thành phần chung của TV5."""
import streamlit as st
import plotly.express as px
from src import analytics as a
from services.store import transactions
from components.ui import (
    BLUE,
    NAVY,
    title,
    fmt,
    money,
    cards,
    tabs,
    reset,
    panel,
    chart,
    table,
    note,
    pct,
)


def sales_plot(df, key, label, line=False, height=210):
    with panel(key):
        st.subheader(label)
        if line:
            fig = px.line(
                df, x=key, y="Revenue", markers=True, color_discrete_sequence=[BLUE]
            )
            fig.update_traces(
                fill="tozeroy", fillcolor="rgba(111,151,194,.12)", line_width=3
            )
            fig.update_xaxes(type="category")
        else:
            fig = px.bar(df, x=key, y="Revenue")
            fig.update_traces(
                marker_color=[
                    NAVY if v == df.Revenue.max() else BLUE for v in df.Revenue
                ]
            )
        if key in ("StockCode", "Country"):
            fig.update_xaxes(type="category", tickangle=-28)
        fig.update_yaxes(tickprefix="£", rangemode="tozero")
        fig.update_traces(hovertemplate="%{x}<br>£%{y:,.2f}<extra></extra>")
        chart(fig, height)


data = transactions()
lo, hi = data.InvoiceDate.min().date(), data.InvoiceDate.max().date()
dates = st.sidebar.date_input(
    "Thời gian", (lo, hi), min_value=lo, max_value=hi, format="DD/MM/YYYY", key="period"
)
countries = st.sidebar.multiselect(
    "Quốc gia",
    sorted(data.Country.dropna().unique()),
    placeholder="Tất cả quốc gia",
    key="country",
)
products = st.sidebar.multiselect(
    "Mã sản phẩm",
    sorted(data.StockCode.dropna().unique()),
    placeholder="Tất cả sản phẩm",
    key="products",
)
reset("period", "country", "products")
title(
    "Tổng quan doanh thu",
    "Doanh thu gộp từ giao dịch hợp lệ, bao gồm đơn hàng thiếu mã khách.",
)
if len(dates) != 2:
    st.info("Chọn đủ ngày bắt đầu và kết thúc.")
    st.stop()
df = a.filter_retail_data(data, *dates, countries, products)
if df.empty:
    st.info("Không có giao dịch phù hợp với bộ lọc đã chọn.")
    st.stop()
k = a.get_overview(df)
cards(
    ("Doanh thu gộp", money(k["total_revenue"]), fmt(len(df)) + " dòng giao dịch"),
    ("Hóa đơn", fmt(k["total_invoices"]), fmt(df.Country.nunique()) + " quốc gia"),
    ("Sản phẩm", fmt(k["total_products"]), fmt(k["total_customers"]) + " khách có mã"),
    (
        "Giá trị đơn trung bình",
        money(k["total_revenue"] / k["total_invoices"], 2),
        "Trên mỗi hóa đơn",
    ),
)
trend, items, geo = tabs("Xu hướng|Sản phẩm & Pareto|Quốc gia", "overview_tab")
if trend.open:
    with trend:
        month = a.revenue_by_month(df)
        week = (
            a.revenue_by_weekday(df)
            .drop(columns="Weekday")
            .set_index("WeekdayNumber")
            .reindex(range(7), fill_value=0)
            .reset_index()
        )
        week["Weekday"] = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
        hours = a.revenue_by_hour(df)
        sales_plot(month, "Month", "Doanh thu theo tháng", True, 220)
        st.caption(
            f"Giao dịch cuối trong bộ lọc đến {df.InvoiceDate.max():%d/%m/%Y}. Lưu ý khi so sánh các tháng chưa đủ ngày."
        )
        l, r = st.columns(2)
        with l:
            sales_plot(week, "Weekday", "Doanh thu theo thứ")
        with r:
            sales_plot(hours, "Hour", "Doanh thu theo giờ")
        with st.expander("Bảng doanh thu và số hóa đơn"):
            for d in (month, week, hours):
                table(d)
if items.open:
    with items:
        top = a.top_products(df)
        pareto, summary = a.get_product_pareto(df)
        note(
            f"{fmt(summary['products_for_80_percent'])} mã hàng ({pct(summary['products_percentage'])}) đóng góp ít nhất 80% doanh thu."
        )
        l, r = st.columns(2)
        with l:
            sales_plot(top, "StockCode", "10 sản phẩm dẫn đầu", height=300)
        with r, panel("pareto"):
            st.subheader("Tỷ trọng doanh thu tích lũy (%)")
            fig = px.line(
                pareto.reset_index(drop=True),
                x=range(1, len(pareto) + 1),
                y="CumulativeRevenueShare",
                color_discrete_sequence=[BLUE],
            )
            fig.add_hline(y=80, line_dash="dot")
            chart(fig, 300)
        table(top)
        with st.expander("Đóng góp doanh thu của các sản phẩm đầu bảng"):
            chart(
                px.bar(
                    pareto.head(20),
                    x="Revenue",
                    y="Description",
                    orientation="h",
                    color_discrete_sequence=[BLUE],
                ),
                620,
            )
        with st.expander("Chi tiết Pareto"):
            table(pareto)
if geo.open:
    with geo:
        g = a.revenue_by_country(df)
        sales_plot(g.head(10), "Country", "10 quốc gia dẫn đầu", height=320)
        table(g)
