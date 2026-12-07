
"""
PAGE 4 - CHIEN LUOC KINH DOANH
TV4 - ONLINE RETAIL ANALYTICS

Trang chỉ hiển thị và nhận thao tác của người dùng. Mọi thuật toán nằm trong
src/business_strategy.py và src/recommendation.py. Không gọi st.set_page_config
(main.py đã gọi).

Nhận CustomerID từ trang khác bằng một trong hai cách:
    st.session_state["selected_customer_id"] = "12347"
    st.switch_page("pages/4_Chien_luoc_kinh_doanh.py")
hoặc query param ?customer_id=12347
"""

import inspect
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# ============================================================
# 1. PROJECT PATH AND IMPORTS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DATA_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"

from src.business_strategy import (
    CAMPAIGN_REQUIRED_COLS,
    campaign_plan_to_csv_bytes,
    export_campaign_plan,
    get_customer_360_profile,
    get_segment_strategy,
    normalize_customer_id,
)

REQUIRED_FILES = {
    "customer_segments.csv": DATA_DIR / "customer_segments.csv",
    "cleaned_customer_retail.parquet": DATA_DIR / "cleaned_customer_retail.parquet",
    "association_rules.csv": DATA_DIR / "association_rules.csv",
    "product_catalog.csv": DATA_DIR / "product_catalog.csv",
    "segment_profiles.csv": DATA_DIR / "segment_profiles.csv",
    "business_strategy.csv": DATA_DIR / "business_strategy.csv",
    "priority_customers.csv": DATA_DIR / "priority_customers.csv",
}

EVALUATION_PATH = DATA_DIR / "strategy_evaluation.csv"


# ============================================================
# 2. PAGE STYLE
# ============================================================

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    h1, h2, h3 {
        font-weight: 700;
    }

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

    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        font-weight: 700;
    }

    hr {
        display: none;
    }

    div[data-testid="stVerticalBlock"] > div {
        gap: 0.8rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 3. COLOR PALETTE
# ============================================================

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

# Cùng bảng màu phân khúc với Trang 2
SEGMENT_COLORS = {
    "Khách hàng giá trị cao": "#AFC8E8",
    "Khách hàng ít hoạt động": "#E8B9C5",
    "Khách hàng tiềm năng": "#E8D5A6",
}

FALLBACK_COLORS = [
    PASTEL["purple"],
    PASTEL["green"],
    PASTEL["blue"],
    PASTEL["pink"],
    PASTEL["yellow"],
]

# Hạng ưu tiên: 1 = cần chăm sóc lại (hồng), các hạng còn lại (xanh)
RANK_COLORS = {
    1: PASTEL["pink"],
    2: PASTEL["blue"],
}


# ============================================================
# 4. REUSABLE FUNCTIONS
# ============================================================

_PLOTLY_SUPPORTS_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters
_DATAFRAME_SUPPORTS_WIDTH = "width" in inspect.signature(st.dataframe).parameters


def render_kpi_card(title, value, background, text_color):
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


def show_chart(fig):
    """Hiển thị biểu đồ Plotly, tương thích Streamlit mới và cũ."""

    if _PLOTLY_SUPPORTS_WIDTH:
        st.plotly_chart(fig, width="stretch")
    else:
        st.plotly_chart(fig, use_container_width=True)


def show_table(data, hide_index=True):
    """Hiển thị bảng, tương thích Streamlit mới và cũ."""

    if _DATAFRAME_SUPPORTS_WIDTH:
        st.dataframe(data, width="stretch", hide_index=hide_index)
    else:
        st.dataframe(data, use_container_width=True, hide_index=hide_index)


def format_money(value):
    return f"£{value:,.2f}"


def segment_color(name, index=0):
    return SEGMENT_COLORS.get(name, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])


def format_recommendations(rec_df):
    """Chuẩn hóa bảng gợi ý của TV3 để hiển thị."""

    columns = [
        c
        for c in [
            "DisplayLabel",
            "support",
            "confidence",
            "lift",
            "matched_antecedents",
        ]
        if c in rec_df.columns
    ]

    result = rec_df[columns].copy()

    if "support" in result.columns:
        result["support"] = (
            pd.to_numeric(result["support"], errors="coerce") * 100
        ).round(2).astype(str) + "%"

    if "confidence" in result.columns:
        result["confidence"] = (
            pd.to_numeric(result["confidence"], errors="coerce") * 100
        ).round(2).astype(str) + "%"

    if "lift" in result.columns:
        result["lift"] = pd.to_numeric(result["lift"], errors="coerce").round(2)

    return result.rename(
        columns={
            "DisplayLabel": "Sản phẩm gợi ý",
            "support": "Support",
            "confidence": "Confidence",
            "lift": "Lift",
            "matched_antecedents": "Kích hoạt từ mã trong giỏ",
        }
    )


def _normalize_id_series(series):
    return (
        series.astype(str)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )


# ============================================================
# 5. LOAD DATA
# ============================================================

missing_files = [
    name for name, path in REQUIRED_FILES.items() if not path.exists()
]

if missing_files:
    st.title("CHIẾN LƯỢC KINH DOANH")
    st.error(
        "Không thể hiển thị trang vì thiếu các tệp: "
        + ", ".join(f"`{name}`" for name in missing_files)
        + ". Hãy chạy `notebooks/05_business_strategy.ipynb` "
        "(và các notebook của TV1, TV2, TV3) để tạo lại."
    )
    st.stop()


# cache_resource: giữ nguyên một bản dữ liệu giao dịch lớn, tránh sao chép mỗi lần chạy lại
@st.cache_resource(show_spinner="Đang nạp dữ liệu chiến lược...")
def load_data():
    segments = pd.read_csv(
        REQUIRED_FILES["customer_segments.csv"],
        dtype={"CustomerID": str},
    )
    segments["CustomerID"] = _normalize_id_series(segments["CustomerID"])

    transactions = pd.read_parquet(
        REQUIRED_FILES["cleaned_customer_retail.parquet"]
    )
    transactions["CustomerID"] = _normalize_id_series(transactions["CustomerID"])
    transactions["StockCode"] = transactions["StockCode"].astype(str).str.strip()
    transactions["InvoiceDate"] = pd.to_datetime(transactions["InvoiceDate"])

    # Gắn ClusterID vào giao dịch để get_segment_strategy() xác định khách thuộc cụm nào
    transactions = transactions.merge(
        segments[["CustomerID", "ClusterID"]],
        on="CustomerID",
        how="inner",
    )

    catalog = pd.read_csv(
        REQUIRED_FILES["product_catalog.csv"],
        dtype={"StockCode": str},
    )
    catalog["StockCode"] = catalog["StockCode"].str.strip()

    priority = pd.read_csv(
        REQUIRED_FILES["priority_customers.csv"],
        dtype={"CustomerID": str},
    )
    priority["CustomerID"] = _normalize_id_series(priority["CustomerID"])

    return {
        "segments": segments,
        "transactions": transactions,
        "rules": pd.read_csv(REQUIRED_FILES["association_rules.csv"]),
        "catalog": catalog,
        "profile": pd.read_csv(REQUIRED_FILES["segment_profiles.csv"]),
        "strategy": pd.read_csv(REQUIRED_FILES["business_strategy.csv"]),
        "priority": priority,
    }


@st.cache_data(show_spinner=False)
def get_cached_segment_strategy(cluster_id):
    data = load_data()

    return get_segment_strategy(
        cluster_id,
        data["strategy"],
        data["profile"],
        data["transactions"],
        data["rules"],
        data["catalog"],
    )


@st.cache_data(show_spinner=False)
def load_reference_date():
    """Đọc ngày tham chiếu RFM từ rfm_metadata.json (không viết cứng)."""

    for folder in (DATA_DIR, MODELS_DIR):
        path = folder / "rfm_metadata.json"

        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as file:
                    return str(json.load(file).get("reference_date"))
            except (OSError, ValueError):
                return None

    return None


@st.cache_data(show_spinner=False)
def load_threshold_evaluation():
    if not EVALUATION_PATH.exists():
        return None

    try:
        return pd.read_csv(EVALUATION_PATH)
    except (OSError, ValueError):
        return None


try:
    data = load_data()

except Exception as e:
    st.error(f"Không thể tải dữ liệu: {e}")
    st.stop()


segments_df = data["segments"]
transactions_df = data["transactions"]
rules_df = data["rules"]
catalog_df = data["catalog"]
profile_df = data["profile"]
strategy_df = data["strategy"]
priority_df = data["priority"]

if strategy_df.empty or profile_df.empty:
    st.warning("Chưa có dữ liệu chiến lược hoặc hồ sơ phân khúc.")
    st.stop()

evaluation_df = load_threshold_evaluation()
reference_date = load_reference_date()


# ============================================================
# 6. SIDEBAR - FILTERS
# ============================================================

st.sidebar.title("BỘ LỌC DỮ LIỆU")

st.sidebar.subheader("Phân khúc phân tích chiến lược")

strategy_sorted = strategy_df.sort_values("ClusterID")

segment_label_to_cluster = {
    f"{row.SegmentName} (ClusterID {int(row.ClusterID)})": int(row.ClusterID)
    for row in strategy_sorted.itertuples()
}

selected_segment_label = st.sidebar.selectbox(
    "Chọn phân khúc",
    options=list(segment_label_to_cluster.keys()),
)

selected_cluster_id = segment_label_to_cluster[selected_segment_label]

st.sidebar.subheader("Khách hàng ưu tiên")

priority_segment_options = sorted(
    priority_df["SegmentName"].dropna().unique().tolist()
)

selected_priority_segments = st.sidebar.multiselect(
    "Lọc theo phân khúc",
    options=priority_segment_options,
    default=priority_segment_options,
)

priority_group_options = (
    priority_df[["PriorityRank", "PriorityGroup"]]
    .drop_duplicates()
    .sort_values("PriorityRank")["PriorityGroup"]
    .tolist()
)

selected_priority_groups = st.sidebar.multiselect(
    "Lọc theo mức ưu tiên",
    options=priority_group_options,
    default=priority_group_options,
)

# Áp dụng bộ lọc cho danh sách ưu tiên
if selected_priority_segments:
    campaign_plan = export_campaign_plan(
        priority_df,
        None
        if len(selected_priority_segments) == len(priority_segment_options)
        else selected_priority_segments,
    )
else:
    campaign_plan = export_campaign_plan(priority_df.iloc[0:0], None)

campaign_plan = campaign_plan[
    campaign_plan["PriorityGroup"].isin(selected_priority_groups)
].reset_index(drop=True)

st.sidebar.markdown("**THÔNG TIN LỌC**")
st.sidebar.write(
    f"Khách hàng ưu tiên: {len(campaign_plan):,}"
)
st.sidebar.write(
    f"Tổng khách hàng ưu tiên: {len(priority_df):,}"
)


# ============================================================
# 7. PAGE TITLE
# ============================================================

st.title("CHIẾN LƯỢC KINH DOANH")

st.markdown(
    """
    Chiến lược chăm sóc khách hàng dựa trên phân khúc RFM (K-Means) và luật kết hợp
    sản phẩm. Các đề xuất dựa trên dữ liệu lịch sử, không phải dự báo rời bỏ
    và không cam kết mức tăng doanh thu.
    """
)

if reference_date:
    st.caption(
        f"Recency được tính đến ngày tham chiếu RFM: {reference_date}."
    )


# ============================================================
# 8. KPI
# ============================================================

st.subheader("CÁC CHỈ SỐ KHÁCH HÀNG ƯU TIÊN")

rank_one_name = (
    priority_df.loc[priority_df["PriorityRank"] == priority_df["PriorityRank"].min(), "PriorityGroup"]
    .iloc[0]
    if not priority_df.empty
    else ""
)

total_priority = len(campaign_plan)
rank_one_count = int((campaign_plan["PriorityGroup"] == rank_one_name).sum())
priority_monetary = pd.to_numeric(
    campaign_plan["Monetary"], errors="coerce"
).sum()

threshold_text = "Chưa có"

if evaluation_df is not None and "IsSelected" in evaluation_df.columns:
    selected_rows = evaluation_df[evaluation_df["IsSelected"] == True]  # noqa: E712

    if not selected_rows.empty:
        threshold_text = (
            f"{int(selected_rows.iloc[0]['RecencyThresholdDays'])} ngày"
        )

col1, col2, col3, col4 = st.columns(4)

with col1:
    render_kpi_card(
        "Khách hàng ưu tiên",
        f"{total_priority:,}",
        "#E8F1FC",
        "#263D59",
    )

with col2:
    render_kpi_card(
        "Ưu tiên cao (cần chăm sóc lại)",
        f"{rank_one_count:,}",
        "#F8EAF0",
        "#59394B",
    )

with col3:
    render_kpi_card(
        "Tổng Monetary của danh sách",
        format_money(priority_monetary),
        "#E8F4EF",
        "#315B4A",
    )

with col4:
    render_kpi_card(
        "Ngưỡng Recency được chọn",
        threshold_text,
        "#F8F1DF",
        "#66552E",
    )


# ============================================================
# 9. SEGMENT OVERVIEW
# ============================================================

st.subheader("TỔNG QUAN CÁC PHÂN KHÚC")

col1, col2 = st.columns(2)

with col1:

    profile_sorted = profile_df.sort_values("ClusterID")

    fig_share = go.Figure()

    fig_share.add_trace(
        go.Bar(
            x=profile_sorted["SegmentName"],
            y=profile_sorted["CustomerPct"],
            name="% khách hàng",
            marker_color=PASTEL["blue"],
            text=profile_sorted["CustomerPct"].map(lambda x: f"{x:.2f}%"),
            textposition="outside",
        )
    )

    fig_share.add_trace(
        go.Bar(
            x=profile_sorted["SegmentName"],
            y=profile_sorted["RevenuePct"],
            name="% doanh thu",
            marker_color=PASTEL["green"],
            text=profile_sorted["RevenuePct"].map(lambda x: f"{x:.2f}%"),
            textposition="outside",
        )
    )

    fig_share.update_layout(
        barmode="group",
        title="Tỷ trọng khách hàng và doanh thu theo phân khúc",
        xaxis_title="",
        yaxis_title="Tỷ trọng (%)",
        legend_title_text="",
    )

    fig_share.update_traces(marker_line_width=0)

    style_chart(fig_share, 420)

    show_chart(fig_share)

with col2:

    if campaign_plan.empty:
        st.info("Không có khách hàng ưu tiên theo bộ lọc hiện tại.")

    else:
        priority_mix = (
            campaign_plan.groupby(
                ["PriorityRank", "PriorityGroup", "SegmentName"]
            )
            .size()
            .reset_index(name="CustomerCount")
            .sort_values("PriorityRank")
        )

        group_colors = {}

        for index, row in enumerate(
            priority_mix.drop_duplicates("PriorityGroup").itertuples()
        ):
            group_colors[row.PriorityGroup] = RANK_COLORS.get(
                int(row.PriorityRank),
                FALLBACK_COLORS[index % len(FALLBACK_COLORS)],
            )

        fig_mix = px.bar(
            priority_mix,
            x="SegmentName",
            y="CustomerCount",
            color="PriorityGroup",
            text="CustomerCount",
            color_discrete_map=group_colors,
            labels={
                "SegmentName": "Phân khúc",
                "CustomerCount": "Số khách hàng",
                "PriorityGroup": "Mức ưu tiên",
            },
            title="Khách hàng ưu tiên theo phân khúc và mức ưu tiên",
        )

        fig_mix.update_traces(
            textposition="inside",
            marker_line_width=0,
        )

        fig_mix.update_layout(
            barmode="stack",
            xaxis_title="",
            yaxis_title="Số khách hàng",
            legend_title_text="",
            legend=dict(orientation="h", y=-0.25),
        )

        style_chart(fig_mix, 420)

        show_chart(fig_mix)


# ============================================================
# 10. STRATEGY BY SEGMENT
# ============================================================

st.subheader("CHIẾN LƯỢC THEO PHÂN KHÚC")

try:
    segment_result = get_cached_segment_strategy(selected_cluster_id)

    if segment_result is None:
        st.warning(
            "Không tìm thấy thông tin chiến lược cho phân khúc đã chọn."
        )

    else:
        profile = segment_result["profile"]
        strategy = segment_result["strategy"]

        st.markdown(f"**Phân khúc:** {segment_result['segment_name']}")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            render_kpi_card(
                "Số khách hàng",
                f"{int(profile['CustomerCount']):,}",
                "#E8F1FC",
                "#263D59",
            )

        with col2:
            render_kpi_card(
                "Tỷ lệ khách hàng",
                f"{float(profile['CustomerPct']):.2f}%",
                "#F8EAF0",
                "#59394B",
            )

        with col3:
            render_kpi_card(
                "Tỷ trọng doanh thu",
                f"{float(profile['RevenuePct']):.2f}%",
                "#E8F4EF",
                "#315B4A",
            )

        with col4:
            render_kpi_card(
                "Giá trị đơn trung bình",
                format_money(float(profile["AvgOrderValue"])),
                "#F8F1DF",
                "#66552E",
            )

        st.markdown("**ĐẶC ĐIỂM RFM CỦA PHÂN KHÚC**")

        rfm_table = pd.DataFrame(
            {
                "Chỉ số": [
                    "Recency (ngày)",
                    "Frequency (số hóa đơn)",
                    "Monetary (£)",
                ],
                "Trung bình": [
                    f"{profile['Recency_Mean']:,.2f}",
                    f"{profile['Frequency_Mean']:,.2f}",
                    f"{profile['Monetary_Mean']:,.2f}",
                ],
                "Trung vị": [
                    f"{profile['Recency_Median']:,.2f}",
                    f"{profile['Frequency_Median']:,.2f}",
                    f"{profile['Monetary_Median']:,.2f}",
                ],
            }
        )

        show_table(rfm_table)

        st.markdown("**CHIẾN LƯỢC CHĂM SÓC ĐỀ XUẤT**")

        st.info(f"**Mục tiêu kinh doanh:** {strategy.get('BusinessGoal', '')}")
        st.markdown(f"**Hành động đề xuất:** {strategy.get('CareActions', '')}")
        st.markdown(f"**Căn cứ số liệu RFM:** {strategy.get('EvidenceRFM', '')}")
        st.markdown(f"**Ghi chú bán kèm:** {strategy.get('CrossSellNote', '')}")

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**GIỎ HÀNG ĐẠI DIỆN CỦA PHÂN KHÚC**")
            st.caption(segment_result["basket_note"])

            basket = segment_result["representative_basket"]

            if basket.empty:
                st.warning("Phân khúc này chưa có dữ liệu để tạo giỏ hàng đại diện.")

            else:
                label_column = (
                    "DisplayLabel" if "DisplayLabel" in basket.columns else "Description"
                )

                show_table(
                    basket[[label_column, "InvoiceCount"]].rename(
                        columns={
                            label_column: "Sản phẩm",
                            "InvoiceCount": "Số hóa đơn có sản phẩm",
                        }
                    )
                )

        with col2:
            st.markdown("**SẢN PHẨM BÁN KÈM TỪ LUẬT KẾT HỢP**")

            segment_recs = segment_result["recommendations"]

            if segment_recs.empty:
                st.info(
                    segment_result["message"]
                    or "Không có sản phẩm bán kèm phù hợp."
                )

            else:
                show_table(format_recommendations(segment_recs))

except Exception as e:
    st.error(f"Không thể hiển thị chiến lược theo phân khúc: {e}")


# ============================================================
# 11. CUSTOMER 360 PROFILE
# ============================================================

st.subheader("HỒ SƠ KHÁCH HÀNG 360°")

try:
    # Nhận CustomerID từ trang khác (session_state) hoặc query param ở lần mở đầu tiên
    incoming_customer_id = st.session_state.pop("selected_customer_id", None)

    if incoming_customer_id:
        st.session_state["tv4_customer_id"] = (
            normalize_customer_id(incoming_customer_id) or ""
        )

    elif "tv4_customer_id" not in st.session_state:
        st.session_state["tv4_customer_id"] = (
            normalize_customer_id(st.query_params.get("customer_id")) or "12347"
        )

    customer_id_input = st.text_input(
        "Nhập CustomerID",
        key="tv4_customer_id",
        help="Có thể nhập 12347 hoặc 12347.0.",
    )

    if not (customer_id_input or "").strip():
        st.info("Nhập CustomerID để xem hồ sơ khách hàng.")

    else:
        customer_profile = get_customer_360_profile(
            customer_id_input,
            transactions_df,
            segments_df,
            strategy_df,
            rules_df,
            catalog_df,
        )

        if customer_profile is None:
            st.warning(
                "Không tìm thấy CustomerID trong dữ liệu phân khúc."
            )

        else:
            st.markdown(f"**Khách hàng:** {customer_profile['customer_id']}")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                render_kpi_card(
                    "Recency",
                    f"{customer_profile['rfm']['Recency']:,} ngày",
                    "#E8F1FC",
                    "#263D59",
                )

            with col2:
                render_kpi_card(
                    "Frequency",
                    f"{customer_profile['rfm']['Frequency']:,}",
                    "#F8EAF0",
                    "#59394B",
                )

            with col3:
                render_kpi_card(
                    "Monetary",
                    format_money(customer_profile["rfm"]["Monetary"]),
                    "#E8F4EF",
                    "#315B4A",
                )

            with col4:
                render_kpi_card(
                    "ClusterID",
                    str(customer_profile["segment"]["ClusterID"]),
                    "#F8F1DF",
                    "#66552E",
                )

            st.markdown(
                f"**SegmentName:** {customer_profile['segment']['SegmentName']}"
            )

            tab_frequent, tab_invoice, tab_recommend, tab_strategy = st.tabs(
                [
                    "Sản phẩm thường mua",
                    "Hóa đơn gần nhất",
                    "Gợi ý cá nhân hóa",
                    "Chiến lược chăm sóc",
                ]
            )

            with tab_frequent:
                frequent = customer_profile["frequent_products"]

                if frequent.empty:
                    st.info("Chưa có dữ liệu giao dịch chi tiết của khách hàng này.")

                else:
                    label_column = (
                        "DisplayLabel" if "DisplayLabel" in frequent.columns else "StockCode"
                    )

                    show_table(
                        frequent[
                            [label_column, "InvoiceCount", "TotalQuantity", "TotalRevenue"]
                        ].rename(
                            columns={
                                label_column: "Sản phẩm",
                                "InvoiceCount": "Số hóa đơn",
                                "TotalQuantity": "Tổng số lượng",
                                "TotalRevenue": "Tổng doanh thu (£)",
                            }
                        )
                    )

                    st.caption("Xếp theo số hóa đơn có chứa sản phẩm (tối đa 10 sản phẩm).")

            with tab_invoice:
                latest_invoice = customer_profile["latest_invoice"]

                if latest_invoice["invoice_no"] is None:
                    st.info("Không có hóa đơn để hiển thị.")

                else:
                    st.markdown(
                        f"**Hóa đơn:** {latest_invoice['invoice_no']} - "
                        f"{pd.Timestamp(latest_invoice['invoice_date']):%d/%m/%Y %H:%M}"
                    )

                    items = latest_invoice["items"]

                    label_column = (
                        "DisplayLabel" if "DisplayLabel" in items.columns else "StockCode"
                    )

                    show_table(
                        items[
                            [label_column, "Quantity", "UnitPrice", "Revenue"]
                        ].rename(
                            columns={
                                label_column: "Sản phẩm",
                                "Quantity": "Số lượng",
                                "UnitPrice": "Đơn giá (£)",
                                "Revenue": "Doanh thu (£)",
                            }
                        )
                    )

            with tab_recommend:
                st.caption(
                    "Dùng hóa đơn thực tế gần nhất làm đầu vào cho luật kết hợp; "
                    "không gộp toàn bộ lịch sử mua hàng."
                )

                personal_recs = customer_profile["personalized_recommendations"]

                if personal_recs.empty:
                    st.info(
                        customer_profile["recommendation_message"]
                        or "Không có gợi ý phù hợp."
                    )

                else:
                    show_table(format_recommendations(personal_recs))

            with tab_strategy:
                customer_strategy = customer_profile["strategy"]

                if not customer_strategy:
                    st.info("Chưa có chiến lược cho phân khúc của khách hàng này.")

                else:
                    st.info(
                        f"**Mục tiêu kinh doanh:** {customer_strategy.get('BusinessGoal', '')}"
                    )
                    st.markdown(
                        f"**Hành động đề xuất:** {customer_strategy.get('CareActions', '')}"
                    )

except Exception as e:
    st.error(f"Không thể hiển thị hồ sơ khách hàng: {e}")


# ============================================================
# 12. PRIORITY CUSTOMER LIST
# ============================================================

st.subheader("DANH SÁCH KHÁCH HÀNG ƯU TIÊN")

try:
    if campaign_plan.empty:
        st.warning(
            "Không có khách hàng ưu tiên phù hợp với điều kiện lọc."
        )

    else:
        display_columns = CAMPAIGN_REQUIRED_COLS + [
            c for c in ("PriorityGroup",) if c in campaign_plan.columns
        ]

        plan_table = campaign_plan[display_columns].copy()

        plan_table["Recency"] = pd.to_numeric(plan_table["Recency"], errors="coerce")
        plan_table["Frequency"] = pd.to_numeric(plan_table["Frequency"], errors="coerce")
        plan_table["Monetary"] = pd.to_numeric(plan_table["Monetary"], errors="coerce")

        show_table(
            plan_table.style.format(
                {
                    "Recency": "{:,.0f}",
                    "Frequency": "{:,.0f}",
                    "Monetary": "£{:,.2f}",
                }
            )
        )

        st.caption(
            f"Đang hiển thị {len(plan_table):,} khách hàng "
            "theo bộ lọc đã chọn."
        )

    st.download_button(
        "Tải kế hoạch chiến dịch (CSV)",
        data=campaign_plan_to_csv_bytes(campaign_plan),
        file_name="ke_hoach_chien_dich.csv",
        mime="text/csv",
        disabled=campaign_plan.empty,
    )

    with st.expander("Căn cứ lựa chọn ngưỡng ưu tiên"):

        if evaluation_df is None:
            st.info("Chưa có tệp `strategy_evaluation.csv` để hiển thị căn cứ ngưỡng.")

        else:
            st.markdown(
                """
                Khách hàng giá trị cao là khách có Monetary thuộc 25% cao nhất.
                Nhóm cần chăm sóc lại là khách giá trị cao có Recency vượt
                ngưỡng chu kỳ mua sắm thực tế. Bảng dưới so sánh các phương án
                ngưỡng đã thử.
                """
            )

            show_table(
                evaluation_df.drop(
                    columns=[
                        c for c in ("SelectionRationale",) if c in evaluation_df.columns
                    ]
                )
            )

            if "IsSelected" in evaluation_df.columns and "SelectionRationale" in evaluation_df.columns:
                chosen = evaluation_df[evaluation_df["IsSelected"] == True]  # noqa: E712

                if not chosen.empty:
                    st.caption(str(chosen.iloc[0]["SelectionRationale"]))

except Exception as e:
    st.error(f"Không thể hiển thị danh sách khách hàng ưu tiên: {e}")


# ============================================================
# 13. FOOTER
# ============================================================

st.caption("Nguồn dữ liệu: Online Retail")
