
"""
PAGE 1 - TONG QUAN DOANH THU
TV1 - ONLINE RETAIL ANALYTICS
"""

import sys
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# ============================================================
# 1. PROJECT PATH AND IMPORTS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analytics import (
    load_retail_data,
    filter_retail_data,
    get_dashboard_kpis,
    get_monthly_revenue,
    get_weekday_revenue,
    get_hourly_revenue,
    get_country_revenue,
    get_product_revenue,
    get_product_pareto,
)


# ============================================================
# 2. PAGE STYLE
# ============================================================

st.markdown(
    """
    <style>
    /* Main page */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    h1, h2, h3 {
        font-weight: 700;
    }

    /* KPI cards */
    .kpi-card {
        padding: 20px;
        border-radius: 12px;
        min-height: 115px;
        margin-bottom: 10px;
    }

    .kpi-title {
        font-size: 14px;
        font-weight: 500;
        margin-bottom: 10px;
    }

    .kpi-value {
        font-size: 27px;
        font-weight: 800;
        line-height: 1.3;
    }

    /* Sidebar */
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        font-weight: 700;
    }

    /* Remove unnecessary horizontal separators */
    hr {
        display: none;
    }

    /* Section spacing */
    div[data-testid="stVerticalBlock"] > div {
        gap: 0.8rem;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# Pastel color palette
PASTEL = {
    "blue": "#AFC8E8",
    "purple": "#C8B9DF",
    "green": "#A9D5CE",
    "pink": "#E8B9C5",
    "yellow": "#E8D5A6",
    "dark_blue": "#829FC5",
    "dark_purple": "#9D8BBE",
    "line": "#7899BF",
    "threshold": "#D88C9A",
    "grid": "#EAEAEA",
}


# ============================================================
# 3. REUSABLE FUNCTIONS
# ============================================================

def render_kpi_card(title, value, background, text_color):
    """Hiển thị một ô KPI có nền pastel."""

    st.markdown(
        f"""
        <div class="kpi-card" style="background-color: {background};">
            <div class="kpi-title" style="color: {text_color};">
                {title}
            </div>
            <div class="kpi-value" style="color: {text_color};">
                {value}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_chart(fig, height=420):
    """Định dạng chung cho biểu đồ."""

    fig.update_layout(
        height=height,
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(
            family="Arial",
            size=12,
            color="#444444",
        ),
        margin=dict(
            l=55,
            r=35,
            t=65,
            b=55,
        ),
        hoverlabel=dict(
            bgcolor="white",
            font_size=12,
        ),
    )

    fig.update_xaxes(
        showgrid=False,
        showline=False,
        zeroline=False,
    )

    fig.update_yaxes(
        showgrid=True,
        gridcolor=PASTEL["grid"],
        showline=False,
        zeroline=False,
    )

    return fig


def format_revenue_table(df):
    """Định dạng bảng doanh thu."""

    result = df.copy()

    if "Revenue" in result.columns:
        result["Revenue"] = result["Revenue"].map(
            lambda x: f"£{x:,.2f}"
        )

    if "RevenueShare" in result.columns:
        result["RevenueShare"] = result["RevenueShare"].map(
            lambda x: f"{x:.2f}%"
        )

    return result


# ============================================================
# 4. LOAD DATA
# ============================================================

@st.cache_data
def load_data():
    return load_retail_data()


try:
    df = load_data()

except Exception as e:
    st.error(f"Không thể tải dữ liệu: {e}")
    st.stop()


if df.empty:
    st.warning("Dữ liệu không có giao dịch.")
    st.stop()


df["InvoiceDate"] = pd.to_datetime(
    df["InvoiceDate"],
    errors="coerce",
)

df = df.dropna(subset=["InvoiceDate"]).copy()

if df.empty:
    st.warning("Không có dữ liệu ngày tháng hợp lệ.")
    st.stop()


# ============================================================
# 5. SIDEBAR - FILTERS
# ============================================================

st.sidebar.title("BỘ LỌC DỮ LIỆU")

min_date = df["InvoiceDate"].min().date()
max_date = df["InvoiceDate"].max().date()

st.sidebar.subheader("Khoảng thời gian")

selected_dates = st.sidebar.date_input(
    "Chọn ngày bắt đầu và kết thúc",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

if isinstance(selected_dates, (tuple, list)):
    if len(selected_dates) == 2:
        start_date, end_date = selected_dates
    elif len(selected_dates) == 1:
        start_date = selected_dates[0]
        end_date = selected_dates[0]
    else:
        start_date, end_date = min_date, max_date
else:
    start_date = selected_dates
    end_date = selected_dates


st.sidebar.subheader("Quốc gia")

country_options = sorted(
    df["Country"].dropna().unique().tolist()
)

selected_countries = st.sidebar.multiselect(
    "Chọn quốc gia",
    options=country_options,
    default=[],
    placeholder="Tất cả quốc gia",
)


st.sidebar.subheader("Mã sản phẩm")

product_options = sorted(
    df["StockCode"].dropna().astype(str).unique().tolist()
)

selected_products = st.sidebar.multiselect(
    "Chọn mã sản phẩm",
    options=product_options,
    default=[],
    placeholder="Tất cả sản phẩm",
)


# ============================================================
# 6. APPLY FILTERS
# ============================================================

filtered_df = filter_retail_data(
    df,
    start_date=start_date,
    end_date=end_date,
    countries=selected_countries or None,
    products=selected_products or None,
)


st.sidebar.markdown("**THÔNG TIN LỌC**")

st.sidebar.write(
    f"Số giao dịch: {len(filtered_df):,}"
)

st.sidebar.write(
    f"Từ ngày: {start_date.strftime('%d/%m/%Y')}"
)

st.sidebar.write(
    f"Đến ngày: {end_date.strftime('%d/%m/%Y')}"
)


# ============================================================
# 7. PAGE TITLE
# ============================================================

st.title("TỔNG QUAN DOANH THU")

st.markdown(
    """
    Tổng hợp tình hình kinh doanh thông qua doanh thu,
    hóa đơn, khách hàng, sản phẩm và mức độ đóng góp doanh thu
    theo thời gian, quốc gia và sản phẩm.
    """
)


if filtered_df.empty:
    st.warning(
        "Không có giao dịch phù hợp với các điều kiện lọc."
    )
    st.stop()


# ============================================================
# 8. KPI
# ============================================================

st.subheader("CÁC CHỈ SỐ KINH DOANH")

kpi = get_dashboard_kpis(filtered_df)

col1, col2, col3, col4 = st.columns(4)

with col1:
    render_kpi_card(
        "Tổng doanh thu",
        f"£{kpi['total_revenue']:,.2f}",
        "#E8F1FC",
        "#263D59",
    )

with col2:
    render_kpi_card(
        "Số hóa đơn",
        f"{kpi['total_invoices']:,}",
        "#F8EAF0",
        "#59394B",
    )

with col3:
    render_kpi_card(
        "Khách hàng có mã",
        f"{kpi['total_customers']:,}",
        "#E8F4EF",
        "#315B4A",
    )

with col4:
    render_kpi_card(
        "Tổng sản phẩm",
        f"{kpi['total_products']:,}",
        "#F8F1DF",
        "#66552E",
    )


# ============================================================
# 9. MONTHLY REVENUE
# ============================================================

st.subheader("DOANH THU THEO THÁNG")

monthly_df = get_monthly_revenue(filtered_df)

if not monthly_df.empty:

    fig_month = px.bar(
        monthly_df,
        x="Month",
        y="Revenue",
        text_auto=".3s",
        color_discrete_sequence=[PASTEL["blue"]],
        labels={
            "Month": "Tháng",
            "Revenue": "Doanh thu (£)",
        },
        title="Doanh thu bán hàng theo tháng",
    )

    fig_month.update_traces(
        marker_line_width=0,
        textposition="outside",
    )

    fig_month.update_layout(
        xaxis_title="Tháng",
        yaxis_title="Doanh thu (£)",
        showlegend=False,
        hovermode="x unified",
    )

    style_chart(fig_month, 400)

    st.plotly_chart(
        fig_month,
        use_container_width=True,
    )

else:
    st.info("Không có dữ liệu doanh thu theo tháng.")


# ============================================================
# 10. WEEKDAY REVENUE
# ============================================================

st.subheader("DOANH THU THEO NGÀY TRONG TUẦN")

weekday_df = get_weekday_revenue(filtered_df)

if not weekday_df.empty:

    weekday_names = {
        "Monday": "Thứ Hai",
        "Tuesday": "Thứ Ba",
        "Wednesday": "Thứ Tư",
        "Thursday": "Thứ Năm",
        "Friday": "Thứ Sáu",
        "Saturday": "Thứ Bảy",
        "Sunday": "Chủ Nhật",
    }

    weekday_df = weekday_df.copy()

    weekday_df["WeekdayVN"] = weekday_df["Weekday"].map(
        weekday_names
    )

    fig_weekday = px.bar(
        weekday_df,
        x="WeekdayVN",
        y="Revenue",
        text_auto=".3s",
        color_discrete_sequence=[PASTEL["purple"]],
        labels={
            "WeekdayVN": "Ngày trong tuần",
            "Revenue": "Doanh thu (£)",
        },
        title="Doanh thu theo ngày trong tuần",
    )

    fig_weekday.update_traces(
        textposition="outside",
        marker_line_width=0,
    )

    fig_weekday.update_layout(
        xaxis_title="Ngày trong tuần",
        yaxis_title="Doanh thu (£)",
        showlegend=False,
    )

    style_chart(fig_weekday, 400)

    st.plotly_chart(
        fig_weekday,
        use_container_width=True,
    )

else:
    st.info("Không có dữ liệu theo ngày trong tuần.")


# ============================================================
# 11. HOURLY REVENUE
# ============================================================

st.subheader("DOANH THU THEO GIỜ")

hourly_df = get_hourly_revenue(filtered_df)

if not hourly_df.empty:

    fig_hour = px.bar(
        hourly_df,
        x="Hour",
        y="Revenue",
        color_discrete_sequence=[PASTEL["green"]],
        labels={
            "Hour": "Giờ trong ngày",
            "Revenue": "Doanh thu (£)",
        },
        title="Doanh thu theo từng giờ trong ngày",
    )

    fig_hour.update_layout(
        xaxis=dict(
            title="Giờ trong ngày",
            tickmode="linear",
            dtick=1,
        ),
        yaxis_title="Doanh thu (£)",
        showlegend=False,
    )

    style_chart(fig_hour, 400)

    st.plotly_chart(
        fig_hour,
        use_container_width=True,
    )

else:
    st.info("Không có dữ liệu theo giờ.")


# ============================================================
# 12. TOP 10 PRODUCTS
# ============================================================

st.subheader("TOP 10 SẢN PHẨM ĐÓNG GÓP DOANH THU")

product_df = get_product_revenue(filtered_df)

if not product_df.empty:

    top_product_df = product_df.head(10).copy()

    top_product_df["ProductName"] = (
        top_product_df["StockCode"].astype(str)
        + " - "
        + top_product_df["Description"].fillna("Không có mô tả")
    )

    fig_product = px.bar(
        top_product_df.sort_values("Revenue"),
        x="Revenue",
        y="ProductName",
        orientation="h",
        color_discrete_sequence=[PASTEL["pink"]],
        labels={
            "Revenue": "Doanh thu (£)",
            "ProductName": "Sản phẩm",
        },
        title="Top 10 sản phẩm theo doanh thu",
    )

    fig_product.update_layout(
        xaxis_title="Doanh thu (£)",
        yaxis_title="",
        showlegend=False,
    )

    style_chart(fig_product, 500)

    st.plotly_chart(
        fig_product,
        use_container_width=True,
    )

    st.markdown("**Chi tiết Top 10 sản phẩm**")

    product_table = top_product_df[
        [
            "StockCode",
            "Description",
            "Revenue",
            "RevenueShare",
            "Quantity",
        ]
    ].copy()

    product_table = format_revenue_table(product_table)

    product_table["Quantity"] = product_table[
        "Quantity"
    ].map(lambda x: f"{x:,}")

    st.dataframe(
        product_table,
        use_container_width=True,
        hide_index=True,
    )

else:
    st.info("Không có dữ liệu sản phẩm.")


# ============================================================
# 13. PARETO ANALYSIS - REDESIGNED
# ============================================================

st.subheader("PHÂN TÍCH PARETO SẢN PHẨM")

st.caption(
    "Phân tích mức độ tập trung doanh thu trong danh mục sản phẩm. "
    "Các sản phẩm được sắp xếp theo doanh thu giảm dần."
)

pareto_df, pareto_summary = get_product_pareto(filtered_df)

if not pareto_df.empty:

    # --------------------------------------------------------
    # Prepare complete Pareto data
    # --------------------------------------------------------

    pareto_all = pareto_df.copy().reset_index(drop=True)

    pareto_all["Rank"] = range(1, len(pareto_all) + 1)

    pareto_all["StockCode"] = (
        pareto_all["StockCode"].astype(str)
    )

    # Find the first product rank reaching 80%
    threshold_rows = pareto_all[
        pareto_all["CumulativeRevenueShare"] >= 80
    ]

    if not threshold_rows.empty:
        threshold_row = threshold_rows.iloc[0]
        threshold_rank = int(threshold_row["Rank"])
        threshold_share = float(
            threshold_row["CumulativeRevenueShare"]
        )
        threshold_code = threshold_row["StockCode"]
    else:
        threshold_rank = None
        threshold_share = None
        threshold_code = None

    # --------------------------------------------------------
    # Pareto KPIs
    # --------------------------------------------------------

    st.markdown("**KẾT QUẢ PHÂN TÍCH PARETO**")

    pareto_col1, pareto_col2, pareto_col3 = st.columns(3)

    with pareto_col1:
        render_kpi_card(
            "Tổng số sản phẩm",
            f"{pareto_summary['total_products']:,}",
            "#E8F1FC",
            "#263D59",
        )

    with pareto_col2:
        render_kpi_card(
            "Sản phẩm đạt ngưỡng 80%",
            f"{pareto_summary['products_for_80_percent']:,}",
            "#F1EAF7",
            "#514064",
        )

    with pareto_col3:
        render_kpi_card(
            "Tỷ lệ sản phẩm",
            f"{pareto_summary['products_percentage']:.2f}%",
            "#E9F4EE",
            "#315B4A",
        )

    # --------------------------------------------------------
    # Chart 1: Top 20 products by revenue
    # --------------------------------------------------------

    st.markdown("**1. Top 20 sản phẩm theo doanh thu**")

    pareto_top20 = pareto_all.head(20).copy()

    pareto_top20["ProductName"] = (
        pareto_top20["StockCode"]
        + " - "
        + pareto_top20["Description"].fillna("Không có mô tả")
    )

    pareto_top20 = pareto_top20.sort_values(
        "Revenue",
        ascending=True,
    )

    fig_pareto_bar = go.Figure()

    fig_pareto_bar.add_trace(
        go.Bar(
            x=pareto_top20["Revenue"],
            y=pareto_top20["ProductName"],
            orientation="h",
            marker=dict(
                color=PASTEL["purple"],
                line=dict(width=0),
            ),
            text=[
                f"£{value:,.0f}"
                for value in pareto_top20["Revenue"]
            ],
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Doanh thu: £%{x:,.2f}"
                "<extra></extra>"
            ),
            name="Doanh thu",
        )
    )

    fig_pareto_bar.update_layout(
        title="20 sản phẩm có doanh thu cao nhất",
        xaxis_title="Doanh thu (£)",
        yaxis_title="",
        showlegend=False,
        margin=dict(
            l=240,
            r=80,
            t=65,
            b=50,
        ),
    )

    fig_pareto_bar.update_xaxes(
        showgrid=True,
        gridcolor=PASTEL["grid"],
    )

    fig_pareto_bar.update_yaxes(
        showgrid=False,
        autorange=True,
    )

    style_chart(fig_pareto_bar, 650)

    st.plotly_chart(
        fig_pareto_bar,
        use_container_width=True,
    )

    # --------------------------------------------------------
    # Chart 2: Cumulative revenue share - all products
    # --------------------------------------------------------

    st.markdown("**2. Tỷ lệ doanh thu tích lũy trên toàn bộ sản phẩm**")

    fig_pareto_line = go.Figure()

    fig_pareto_line.add_trace(
        go.Scatter(
            x=pareto_all["Rank"],
            y=pareto_all["CumulativeRevenueShare"],
            mode="lines",
            name="Doanh thu tích lũy",
            line=dict(
                color=PASTEL["dark_blue"],
                width=3,
            ),
            hovertemplate=(
                "Thứ hạng sản phẩm: %{x:,}<br>"
                "Doanh thu tích lũy: %{y:.2f}%"
                "<extra></extra>"
            ),
        )
    )

    # 80% reference line
    fig_pareto_line.add_hline(
        y=80,
        line_dash="dash",
        line_color=PASTEL["threshold"],
        line_width=2,
        annotation_text="Ngưỡng 80%",
        annotation_position="bottom right",
    )

    # Mark the point where cumulative revenue reaches 80%
    if threshold_rank is not None:

        fig_pareto_line.add_trace(
            go.Scatter(
                x=[threshold_rank],
                y=[threshold_share],
                mode="markers+text",
                name="Điểm đạt 80%",
                marker=dict(
                    color=PASTEL["threshold"],
                    size=12,
                    line=dict(
                        color="white",
                        width=2,
                    ),
                ),
                text=[
                    f"{threshold_rank:,} sản phẩm"
                ],
                textposition="top right",
                hovertemplate=(
                    "Thứ hạng: %{x:,}<br>"
                    "Tỷ lệ tích lũy: %{y:.2f}%"
                    "<extra></extra>"
                ),
            )
        )

    fig_pareto_line.update_layout(
        title="Đường tích lũy doanh thu theo thứ hạng sản phẩm",
        xaxis_title="Thứ hạng sản phẩm (doanh thu giảm dần)",
        yaxis_title="Tỷ lệ doanh thu tích lũy (%)",
        yaxis=dict(
            range=[0, 105],
            ticksuffix="%",
            dtick=20,
        ),
        xaxis=dict(
            rangemode="tozero",
        ),
        hovermode="x",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
        margin=dict(
            l=65,
            r=35,
            t=80,
            b=65,
        ),
    )

    style_chart(fig_pareto_line, 450)

    st.plotly_chart(
        fig_pareto_line,
        use_container_width=True,
    )

    # --------------------------------------------------------
    # Pareto interpretation
    # --------------------------------------------------------

    st.markdown("**NHẬN XÉT KẾT QUẢ**")

    if threshold_rank is not None:

        st.success(
            f"Có {threshold_rank:,} sản phẩm đầu tiên "
            f"đóng góp khoảng {threshold_share:.2f}% tổng doanh thu. "
            f"Nhóm này chiếm {pareto_summary['products_percentage']:.2f}% "
            f"tổng số sản phẩm."
        )

    else:
        st.info(
            "Không xác định được vị trí đạt ngưỡng doanh thu tích lũy 80%."
        )

else:
    st.info("Không có dữ liệu để phân tích Pareto.")


# ============================================================
# 14. TOP 10 COUNTRIES
# ============================================================

st.subheader("TOP 10 QUỐC GIA ĐÓNG GÓP DOANH THU")

country_df = get_country_revenue(filtered_df)

if not country_df.empty:

    top_country_df = country_df.head(10).copy()

    fig_country = px.bar(
        top_country_df.sort_values("Revenue"),
        x="Revenue",
        y="Country",
        orientation="h",
        color_discrete_sequence=[PASTEL["yellow"]],
        labels={
            "Revenue": "Doanh thu (£)",
            "Country": "Quốc gia",
        },
        title="Top 10 quốc gia theo doanh thu",
    )

    fig_country.update_layout(
        xaxis_title="Doanh thu (£)",
        yaxis_title="Quốc gia",
        showlegend=False,
    )

    style_chart(fig_country, 450)

    st.plotly_chart(
        fig_country,
        use_container_width=True,
    )

    st.markdown("**Chi tiết Top 10 quốc gia**")

    country_table = top_country_df[
        [
            "Country",
            "Revenue",
            "RevenueShare",
            "InvoiceCount",
            "CustomerCount",
            "Quantity",
        ]
    ].copy()

    country_table = format_revenue_table(country_table)

    for col in ["InvoiceCount", "CustomerCount", "Quantity"]:
        country_table[col] = country_table[col].map(
            lambda x: f"{x:,}"
        )

    st.dataframe(
        country_table,
        use_container_width=True,
        hide_index=True,
    )

else:
    st.info("Không có dữ liệu quốc gia.")


# ============================================================
# 15. FOOTER
# ============================================================

st.caption("Nguồn dữ liệu: Online Retail")
