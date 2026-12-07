
"""
PAGE 2 - PHAN KHUC KHACH HANG
TV2 - ONLINE RETAIL ANALYTICS
"""

from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# ============================================================
# 1. PROJECT PATH
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "outputs" / "tables"

SEGMENT_PATH = DATA_DIR / "customer_segments.csv"
QUANTILE_PATH = DATA_DIR / "customer_rfm_quantile.csv"
EVALUATION_PATH = OUTPUT_DIR / "cluster_evaluation.csv"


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

SEGMENT_COLORS = {
    "Khách hàng giá trị cao": "#AFC8E8",
    "Khách hàng ít hoạt động": "#E8B9C5",
    "Khách hàng tiềm năng": "#E8D5A6",
}

QUANTILE_COLORS = {
    "High Value": "#A9D5CE",
    "Medium Value": "#E8D5A6",
    "Low Value": "#E8B9C5",
}


# ============================================================
# 4. REUSABLE FUNCTIONS
# ============================================================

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


def format_money(value):
    return f"£{value:,.2f}"


# ============================================================
# 5. LOAD DATA
# ============================================================

@st.cache_data
def load_data():

    required_segment_columns = [
        "CustomerID",
        "Recency",
        "Frequency",
        "Monetary",
        "ClusterID",
    ]

    required_quantile_columns = [
        "CustomerID",
        "Recency",
        "Frequency",
        "Monetary",
        "R_Score",
        "F_Score",
        "M_Score",
        "RFM_TotalScore",
        "QuantileSegment",
    ]

    if not SEGMENT_PATH.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file: {SEGMENT_PATH}"
        )

    if not QUANTILE_PATH.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file: {QUANTILE_PATH}"
        )

    if not EVALUATION_PATH.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file: {EVALUATION_PATH}"
        )

    segments = pd.read_csv(SEGMENT_PATH)
    quantile = pd.read_csv(QUANTILE_PATH)
    evaluation = pd.read_csv(EVALUATION_PATH)

    missing_segment = [
        col for col in required_segment_columns
        if col not in segments.columns
    ]

    missing_quantile = [
        col for col in required_quantile_columns
        if col not in quantile.columns
    ]

    if missing_segment:
        raise ValueError(
            f"Thiếu cột trong customer_segments.csv: {missing_segment}"
        )

    if missing_quantile:
        raise ValueError(
            f"Thiếu cột trong customer_rfm_quantile.csv: {missing_quantile}"
        )

    numeric_segment = [
        "CustomerID",
        "Recency",
        "Frequency",
        "Monetary",
        "ClusterID",
    ]

    numeric_quantile = [
        "CustomerID",
        "Recency",
        "Frequency",
        "Monetary",
        "R_Score",
        "F_Score",
        "M_Score",
        "RFM_TotalScore",
    ]

    for col in numeric_segment:
        segments[col] = pd.to_numeric(
            segments[col], errors="coerce"
        )

    for col in numeric_quantile:
        quantile[col] = pd.to_numeric(
            quantile[col], errors="coerce"
        )

    segments = segments.dropna(
        subset=numeric_segment
    ).copy()

    quantile = quantile.dropna(
        subset=numeric_quantile + ["QuantileSegment"]
    ).copy()

    segments["CustomerID"] = segments[
        "CustomerID"
    ].astype(int)

    segments["ClusterID"] = segments[
        "ClusterID"
    ].astype(int)

    quantile["CustomerID"] = quantile[
        "CustomerID"
    ].astype(int)

    return segments, quantile, evaluation


try:
    segments_df, quantile_df, evaluation_df = load_data()

except Exception as e:
    st.error(f"Không thể tải dữ liệu: {e}")
    st.stop()


if segments_df.empty:
    st.warning("Không có dữ liệu phân khúc khách hàng.")
    st.stop()


# ============================================================
# 6. SEGMENT INFORMATION
# ============================================================

SEGMENT_NAME_MAP = {
    0: "Khách hàng giá trị cao",
    1: "Khách hàng ít hoạt động",
    2: "Khách hàng tiềm năng",
}

SEGMENT_DESCRIPTION = {
    0: (
        "Nhóm khách hàng có giá trị đóng góp cao, "
        "thể hiện qua hoạt động mua hàng và giá trị chi tiêu."
    ),
    1: (
        "Nhóm khách hàng có thời gian kể từ lần mua gần nhất "
        "lớn hơn hoặc tần suất mua hàng thấp."
    ),
    2: (
        "Nhóm khách hàng có khả năng tiếp tục phát triển "
        "thông qua việc duy trì và gia tăng hoạt động mua hàng."
    ),
}

segments_df["SegmentName"] = segments_df[
    "ClusterID"
].map(SEGMENT_NAME_MAP)

if "SegmentName" in pd.read_csv(SEGMENT_PATH, nrows=1).columns:
    original_segments = pd.read_csv(SEGMENT_PATH)
    if "SegmentName" in original_segments.columns:
        original_map = original_segments.set_index(
            "CustomerID"
        )["SegmentName"]
        segments_df["SegmentName"] = (
            segments_df["CustomerID"].map(original_map)
        )

segments_df["SegmentName"] = segments_df[
    "SegmentName"
].fillna("Chưa xác định")


# ============================================================
# 7. SIDEBAR - FILTERS
# ============================================================

st.sidebar.title("BỘ LỌC DỮ LIỆU")

segment_options = sorted(
    segments_df["SegmentName"].dropna().unique().tolist()
)

selected_segments = st.sidebar.multiselect(
    "Chọn phân khúc khách hàng",
    options=segment_options,
    default=segment_options,
)

filtered_df = segments_df[
    segments_df["SegmentName"].isin(selected_segments)
].copy()

st.sidebar.markdown("**THÔNG TIN LỌC**")
st.sidebar.write(
    f"Số khách hàng: {len(filtered_df):,}"
)
st.sidebar.write(
    f"Tổng số khách hàng: {len(segments_df):,}"
)


# ============================================================
# 8. PAGE TITLE
# ============================================================

st.title("PHÂN KHÚC KHÁCH HÀNG")

st.markdown(
    """
    Đặc điểm khách hàng dựa trên ba chỉ số
    Recency, Frequency và Monetary (RFM). Phương pháp
    K-Means được sử dụng để xác định các nhóm khách hàng
    có hành vi mua hàng tương đồng.
    """
)

if filtered_df.empty:
    st.warning(
        "Không có khách hàng phù hợp với điều kiện lọc."
    )
    st.stop()


# ============================================================
# 9. KPI
# ============================================================

st.subheader("CÁC CHỈ SỐ KHÁCH HÀNG")

total_customers = len(filtered_df)
total_revenue = filtered_df["Monetary"].sum()
average_monetary = filtered_df["Monetary"].mean()
average_frequency = filtered_df["Frequency"].mean()

col1, col2, col3, col4 = st.columns(4)

with col1:
    render_kpi_card(
        "Tổng khách hàng",
        f"{total_customers:,}",
        "#E8F1FC",
        "#263D59",
    )

with col2:
    render_kpi_card(
        "Tổng giá trị Monetary",
        format_money(total_revenue),
        "#F8EAF0",
        "#59394B",
    )

with col3:
    render_kpi_card(
        "Monetary trung bình",
        format_money(average_monetary),
        "#E8F4EF",
        "#315B4A",
    )

with col4:
    render_kpi_card(
        "Frequency trung bình",
        f"{average_frequency:.2f}",
        "#F8F1DF",
        "#66552E",
    )


# ============================================================
# 10. CLUSTER DISTRIBUTION
# ============================================================

st.subheader("PHÂN BỐ KHÁCH HÀNG THEO CỤM")

cluster_count = (
    filtered_df.groupby(
        ["ClusterID", "SegmentName"]
    )
    .size()
    .reset_index(name="CustomerCount")
)

cluster_count["CustomerShare"] = (
    cluster_count["CustomerCount"]
    / cluster_count["CustomerCount"].sum()
    * 100
)

col1, col2 = st.columns(2)

with col1:

    fig_cluster_bar = px.bar(
        cluster_count,
        x="SegmentName",
        y="CustomerCount",
        color="SegmentName",
        text="CustomerCount",
        color_discrete_map=SEGMENT_COLORS,
        labels={
            "SegmentName": "Phân khúc",
            "CustomerCount": "Số khách hàng",
        },
        title="Số lượng khách hàng theo cụm",
    )

    fig_cluster_bar.update_traces(
        textposition="outside",
        marker_line_width=0,
    )

    fig_cluster_bar.update_layout(
        showlegend=False,
        xaxis_title="",
        yaxis_title="Số khách hàng",
    )

    style_chart(fig_cluster_bar, 420)

    st.plotly_chart(
        fig_cluster_bar,
        use_container_width=True,
    )


with col2:

    fig_cluster_pie = px.pie(
        cluster_count,
        names="SegmentName",
        values="CustomerCount",
        color="SegmentName",
        color_discrete_map=SEGMENT_COLORS,
        hole=0.45,
        title="Tỷ trọng khách hàng theo cụm",
    )

    fig_cluster_pie.update_traces(
        textposition="inside",
        textinfo="percent+label",
    )

    fig_cluster_pie.update_layout(
        height=420,
        font=dict(family="Arial", size=12),
        paper_bgcolor="white",
    )

    st.plotly_chart(
        fig_cluster_pie,
        use_container_width=True,
    )


st.markdown("**CHI TIẾT SỐ LƯỢNG VÀ TỶ LỆ KHÁCH HÀNG**")

cluster_table = cluster_count[
    ["ClusterID", "SegmentName", "CustomerCount", "CustomerShare"]
].copy()

cluster_table["CustomerShare"] = cluster_table[
    "CustomerShare"
].map(lambda x: f"{x:.2f}%")

st.dataframe(
    cluster_table,
    use_container_width=True,
    hide_index=True,
)


# ============================================================
# 11. RFM CLUSTER PROFILE
# ============================================================

st.subheader("ĐẶC ĐIỂM RFM CỦA TỪNG CỤM")

profile_mean = (
    filtered_df.groupby("SegmentName")[
        ["Recency", "Frequency", "Monetary"]
    ]
    .mean()
    .reset_index()
)

profile_median = (
    filtered_df.groupby("SegmentName")[
        ["Recency", "Frequency", "Monetary"]
    ]
    .median()
    .reset_index()
)

st.markdown("**Giá trị trung bình RFM**")

st.dataframe(
    profile_mean.style.format({
        "Recency": "{:,.2f}",
        "Frequency": "{:,.2f}",
        "Monetary": "£{:,.2f}",
    }),
    use_container_width=True,
    hide_index=True,
)

st.markdown("**Giá trị trung vị RFM**")

st.dataframe(
    profile_median.style.format({
        "Recency": "{:,.2f}",
        "Frequency": "{:,.2f}",
        "Monetary": "£{:,.2f}",
    }),
    use_container_width=True,
    hide_index=True,
)


# Median RFM charts
metric_options = {
    "Recency": ("Recency", "Số ngày"),
    "Frequency": ("Frequency", "Số hóa đơn"),
    "Monetary": ("Monetary", "Doanh thu (£)"),
}

profile_col1, profile_col2, profile_col3 = st.columns(3)

for col, metric in zip(
    [profile_col1, profile_col2, profile_col3],
    ["Recency", "Frequency", "Monetary"],
):
    with col:

        fig = px.bar(
            profile_median,
            x="SegmentName",
            y=metric,
            color="SegmentName",
            color_discrete_map=SEGMENT_COLORS,
            title=f"Trung vị {metric}",
            labels={
                "SegmentName": "Phân khúc",
                metric: metric_options[metric][1],
            },
        )

        fig.update_layout(
            showlegend=False,
            xaxis_title="",
            yaxis_title=metric_options[metric][1],
        )

        fig.update_traces(marker_line_width=0)

        style_chart(fig, 390)

        st.plotly_chart(
            fig,
            use_container_width=True,
        )


# ============================================================
# 12. K-MEANS EVALUATION
# ============================================================

st.subheader("ĐÁNH GIÁ MÔ HÌNH K-MEANS")

if not evaluation_df.empty:

    # Support common evaluation column names
    column_lookup = {
        str(col).strip().lower().replace(" ", "").replace("_", ""): col
        for col in evaluation_df.columns
    }

    def find_column(candidates):
        for candidate in candidates:
            key = candidate.lower().replace(" ", "").replace("_", "")
            if key in column_lookup:
                return column_lookup[key]
        return None

    k_col = find_column(["K", "n_clusters", "Clusters"])
    inertia_col = find_column(["Inertia", "WCSS"])
    silhouette_col = find_column(
        ["Silhouette", "SilhouetteScore", "Silhouette_Score"]
    )

    if k_col and inertia_col and silhouette_col:

        evaluation_plot = evaluation_df[
            [k_col, inertia_col, silhouette_col]
        ].copy()

        evaluation_plot.columns = [
            "K",
            "Inertia",
            "Silhouette",
        ]

        evaluation_plot["K"] = pd.to_numeric(
            evaluation_plot["K"], errors="coerce"
        )

        evaluation_plot["Inertia"] = pd.to_numeric(
            evaluation_plot["Inertia"], errors="coerce"
        )

        evaluation_plot["Silhouette"] = pd.to_numeric(
            evaluation_plot["Silhouette"], errors="coerce"
        )

        evaluation_plot = evaluation_plot.dropna()

        eval_col1, eval_col2 = st.columns(2)

        with eval_col1:

            fig_elbow = px.line(
                evaluation_plot,
                x="K",
                y="Inertia",
                markers=True,
                color_discrete_sequence=[PASTEL["dark_blue"]],
                title="Elbow Method",
                labels={
                    "K": "Số cụm K",
                    "Inertia": "Inertia",
                },
            )

            fig_elbow.update_traces(
                line=dict(width=3),
                marker=dict(size=9),
            )

            style_chart(fig_elbow, 420)

            st.plotly_chart(
                fig_elbow,
                use_container_width=True,
            )

        with eval_col2:

            fig_silhouette = px.line(
                evaluation_plot,
                x="K",
                y="Silhouette",
                markers=True,
                color_discrete_sequence=[PASTEL["dark_purple"]],
                title="Silhouette Score",
                labels={
                    "K": "Số cụm K",
                    "Silhouette": "Silhouette Score",
                },
            )

            fig_silhouette.update_traces(
                line=dict(width=3),
                marker=dict(size=9),
            )

            style_chart(fig_silhouette, 420)

            st.plotly_chart(
                fig_silhouette,
                use_container_width=True,
            )

        best_row = evaluation_plot.loc[
            evaluation_plot["Silhouette"].idxmax()
        ]

        st.markdown("**KẾT QUẢ ĐÁNH GIÁ**")

        st.write(
            f"K có Silhouette Score cao nhất trong các giá trị "
            f"đã thử nghiệm là **{int(best_row['K'])}**, "
            f"với Silhouette Score = "
            f"**{best_row['Silhouette']:.4f}**."
        )

        st.info(
            "Trong nghiên cứu này, K = 3 được lựa chọn để xây dựng "
            "mô hình phân cụm cuối cùng. Việc lựa chọn cần xem xét "
            "đồng thời Elbow, Silhouette và khả năng diễn giải "
            "đặc điểm của từng nhóm khách hàng."
        )

        st.markdown("**BẢNG KẾT QUẢ ĐÁNH GIÁ**")

        st.dataframe(
            evaluation_plot.style.format({
                "K": "{:.0f}",
                "Inertia": "{:,.4f}",
                "Silhouette": "{:.4f}",
            }),
            use_container_width=True,
            hide_index=True,
        )

    else:
        st.warning(
            "Không nhận diện được các cột K, Inertia và Silhouette "
            "trong cluster_evaluation.csv. "
            f"Các cột hiện có: {evaluation_df.columns.tolist()}"
        )

else:
    st.warning("File đánh giá mô hình không có dữ liệu.")


# ============================================================
# 13. K-MEANS VS RFM QUANTILE
# ============================================================

st.subheader("SO SÁNH K-MEANS VÀ RFM QUANTILE")

st.caption(
    "Đối chiếu kết quả phân nhóm của hai phương pháp trên cùng "
    "tập khách hàng dựa theo CustomerID."
)

comparison_df = segments_df[
    ["CustomerID", "ClusterID", "SegmentName"]
].merge(
    quantile_df[
        ["CustomerID", "QuantileSegment"]
    ],
    on="CustomerID",
    how="inner",
)

if not comparison_df.empty:

    st.markdown("**1. Phân bố khách hàng theo RFM Quantile**")

    quantile_count = (
        comparison_df["QuantileSegment"]
        .value_counts()
        .rename_axis("QuantileSegment")
        .reset_index(name="CustomerCount")
    )

    quantile_count["CustomerShare"] = (
        quantile_count["CustomerCount"]
        / quantile_count["CustomerCount"].sum()
        * 100
    )

    fig_quantile = px.bar(
        quantile_count,
        x="QuantileSegment",
        y="CustomerCount",
        color="QuantileSegment",
        text="CustomerCount",
        color_discrete_map=QUANTILE_COLORS,
        title="Số lượng khách hàng theo RFM Quantile",
        labels={
            "QuantileSegment": "Phân khúc Quantile",
            "CustomerCount": "Số khách hàng",
        },
    )

    fig_quantile.update_traces(
        textposition="outside",
        marker_line_width=0,
    )

    fig_quantile.update_layout(
        showlegend=False,
        xaxis_title="",
        yaxis_title="Số khách hàng",
    )

    style_chart(fig_quantile, 400)

    st.plotly_chart(
        fig_quantile,
        use_container_width=True,
    )

    st.markdown("**2. Bảng đối chiếu hai phương pháp**")

    comparison_table = pd.crosstab(
        comparison_df["SegmentName"],
        comparison_df["QuantileSegment"],
        margins=True,
    )

    st.dataframe(
        comparison_table,
        use_container_width=True,
    )

    st.markdown("**3. Tỷ lệ phân bố theo từng phương pháp**")

    method_col1, method_col2 = st.columns(2)

    with method_col1:

        kmeans_count = (
            comparison_df["SegmentName"]
            .value_counts()
            .rename_axis("Segment")
            .reset_index(name="CustomerCount")
        )

        kmeans_count["Share"] = (
            kmeans_count["CustomerCount"]
            / kmeans_count["CustomerCount"].sum()
            * 100
        )

        st.markdown("**K-Means**")

        st.dataframe(
            kmeans_count.assign(
                Share=kmeans_count["Share"].map(
                    lambda x: f"{x:.2f}%"
                )
            ),
            use_container_width=True,
            hide_index=True,
        )

    with method_col2:

        quantile_summary = (
            comparison_df["QuantileSegment"]
            .value_counts()
            .rename_axis("Segment")
            .reset_index(name="CustomerCount")
        )

        quantile_summary["Share"] = (
            quantile_summary["CustomerCount"]
            / quantile_summary["CustomerCount"].sum()
            * 100
        )

        st.markdown("**RFM Quantile**")

        st.dataframe(
            quantile_summary.assign(
                Share=quantile_summary["Share"].map(
                    lambda x: f"{x:.2f}%"
                )
            ),
            use_container_width=True,
            hide_index=True,
        )

    st.caption(
        f"Số khách hàng được ghép và sử dụng để so sánh: "
        f"{len(comparison_df):,}."
    )

else:
    st.warning(
        "Không có khách hàng chung giữa dữ liệu K-Means "
        "và RFM Quantile."
    )


# ============================================================
# 14. CUSTOMER LOOKUP
# ============================================================

st.subheader("TRA CỨU THÔNG TIN KHÁCH HÀNG")

customer_id_input = st.number_input(
    "Nhập CustomerID",
    min_value=1,
    step=1,
    value=12347,
)

customer_result = segments_df[
    segments_df["CustomerID"] == int(customer_id_input)
]

if not customer_result.empty:

    customer = customer_result.iloc[0]

    cluster_id = int(customer["ClusterID"])
    segment_name = customer["SegmentName"]

    st.markdown(
        f"**Khách hàng:** {int(customer['CustomerID'])}"
    )

    lookup_col1, lookup_col2, lookup_col3, lookup_col4 = st.columns(4)

    with lookup_col1:
        render_kpi_card(
            "Recency",
            f"{customer['Recency']:,.0f} ngày",
            "#E8F1FC",
            "#263D59",
        )

    with lookup_col2:
        render_kpi_card(
            "Frequency",
            f"{customer['Frequency']:,.0f}",
            "#F8EAF0",
            "#59394B",
        )

    with lookup_col3:
        render_kpi_card(
            "Monetary",
            format_money(customer["Monetary"]),
            "#E8F4EF",
            "#315B4A",
        )

    with lookup_col4:
        render_kpi_card(
            "ClusterID",
            str(cluster_id),
            "#F8F1DF",
            "#66552E",
        )

    st.markdown(f"**SegmentName:** {segment_name}")

    if cluster_id in SEGMENT_DESCRIPTION:
        st.info(SEGMENT_DESCRIPTION[cluster_id])

    quantile_result = quantile_df[
        quantile_df["CustomerID"] == int(customer_id_input)
    ]

    if not quantile_result.empty:
        quantile_customer = quantile_result.iloc[0]

        st.markdown(
            f"**Phân khúc theo RFM Quantile:** "
            f"{quantile_customer['QuantileSegment']}"
        )

else:
    st.warning(
        "Không tìm thấy CustomerID trong dữ liệu phân khúc."
    )


# ============================================================
# 15. CUSTOMER DATA TABLE
# ============================================================

st.subheader("DANH SÁCH KHÁCH HÀNG")

display_columns = [
    "CustomerID",
    "Recency",
    "Frequency",
    "Monetary",
    "ClusterID",
    "SegmentName",
]

customer_table = filtered_df[
    display_columns
].copy()

customer_table = customer_table.sort_values(
    "Monetary",
    ascending=False,
)

st.dataframe(
    customer_table.style.format({
        "Recency": "{:,.0f}",
        "Frequency": "{:,.0f}",
        "Monetary": "£{:,.2f}",
    }),
    use_container_width=True,
    hide_index=True,
)

st.caption(
    f"Đang hiển thị {len(customer_table):,} khách hàng "
    "theo bộ lọc đã chọn."
)


# ============================================================
# 16. FOOTER
# ============================================================

st.caption(
    "Nguồn dữ liệu: Online Retail"
)