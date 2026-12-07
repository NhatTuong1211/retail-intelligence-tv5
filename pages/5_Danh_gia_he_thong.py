"""
pages/5_Danh_gia_he_thong.py
Trang 5: Đánh giá hệ thống, trạng thái artifact và thông tin tái lập thực nghiệm (TV5).
Chỉ thực hiện hiển thị và nhận thao tác người dùng; mọi logic kiểm tra nằm trong src/pipeline.py & src/config.py.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    PIPELINE_LOG_PATH,
    PROCESSED_DIR,
    RANDOM_STATE,
    TABLES_DIR,
    resolve_existing_path,
)
from src.pipeline import (
    get_environment_versions,
    inspect_artifacts,
    inspect_modules,
    load_association_metadata,
    load_rfm_metadata,
)

# ============================================================
# 1. ĐỊNH DẠNG GIAO DIỆN ĐỒNG BỘ VỚI TRANG 1, 2, 4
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
        font-size: 26px;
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

PASTEL = {
    "blue": "#AFC8E8",
    "purple": "#C8B9DF",
    "green": "#A9D5CE",
    "pink": "#E8B9C5",
    "yellow": "#E8D5A6",
    "dark_blue": "#829FC5",
    "dark_purple": "#9D8BBE",
    "threshold": "#D88C9A",
    "grid": "#EAEAEA",
}

_PLOTLY_SUPPORTS_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters
_DATAFRAME_SUPPORTS_WIDTH = "width" in inspect.signature(st.dataframe).parameters


def render_kpi_card(title: str, value: str, background: str, text_color: str) -> None:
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


def style_chart(fig: go.Figure, height: int = 400) -> go.Figure:
    fig.update_layout(
        height=height,
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial", size=12, color="#444444"),
        margin=dict(l=55, r=35, t=60, b=50),
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(showgrid=False, showline=False, zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor=PASTEL["grid"], showline=False, zeroline=False)
    return fig


def show_chart(fig: go.Figure) -> None:
    if _PLOTLY_SUPPORTS_WIDTH:
        st.plotly_chart(fig, width="stretch")
    else:
        st.plotly_chart(fig, use_container_width=True)


def show_table(df: pd.DataFrame, hide_index: bool = True) -> None:
    if _DATAFRAME_SUPPORTS_WIDTH:
        st.dataframe(df, width="stretch", hide_index=hide_index)
    else:
        st.dataframe(df, use_container_width=True, hide_index=hide_index)


# ============================================================
# 2. NẠP DỮ LIỆU ĐÁNH GIÁ AN TOÀN (KHÔNG DỪNG TRANG KHI THIẾU LẺ TẺ)
# ============================================================

@st.cache_data(show_spinner=False)
def load_evaluation_bundles():
    quality_path = resolve_existing_path(
        PROCESSED_DIR / "data_quality_summary.csv",
        TABLES_DIR / "data_quality_summary.csv",
    )
    audit_path = TABLES_DIR / "preprocessing_audit.csv"
    cluster_eval_path = resolve_existing_path(
        PROCESSED_DIR / "cluster_evaluation.csv",
        TABLES_DIR / "cluster_evaluation.csv",
    )
    segment_profile_path = PROCESSED_DIR / "segment_profiles.csv"
    customer_seg_path = PROCESSED_DIR / "customer_segments.csv"

    quality_df = pd.read_csv(quality_path) if quality_path.exists() else pd.DataFrame()
    audit_df = pd.read_csv(audit_path) if audit_path.exists() else pd.DataFrame()
    cluster_eval_df = pd.read_csv(cluster_eval_path) if cluster_eval_path.exists() else pd.DataFrame()
    segment_prof_df = pd.read_csv(segment_profile_path) if segment_profile_path.exists() else pd.DataFrame()
    customer_seg_df = pd.read_csv(customer_seg_path) if customer_seg_path.exists() else pd.DataFrame()

    rfm_meta = load_rfm_metadata()
    assoc_meta = load_association_metadata()

    return (
        quality_df,
        audit_df,
        cluster_eval_df,
        segment_prof_df,
        customer_seg_df,
        rfm_meta,
        assoc_meta,
    )


(
    quality_df,
    audit_df,
    cluster_eval_df,
    segment_prof_df,
    customer_seg_df,
    rfm_meta,
    assoc_meta,
) = load_evaluation_bundles()

artifacts_df = inspect_artifacts()
modules_df = inspect_modules()

# ============================================================
# 3. THANH BÊN – LỌC TRẠNG THÁI KIỂM TRA & LÀM MỚI
# ============================================================

st.sidebar.title("KIỂM TRA HỆ THỐNG")
owner_options = ["TV1", "TV2", "TV3", "TV4"]
selected_owners = st.sidebar.multiselect(
    "Lọc artifact theo thành viên",
    options=owner_options,
    default=owner_options,
)
only_issues = st.sidebar.checkbox("Chỉ hiển thị tệp thiếu / lỗi", value=False)

if st.sidebar.button("🔄 Làm mới trạng thái kiểm tra", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

valid_art_count = int(artifacts_df["Hợp lệ"].sum())
total_art_count = len(artifacts_df)
valid_mod_count = int(modules_df["Hợp lệ"].sum())
total_mod_count = len(modules_df)

st.sidebar.markdown("**TÓM TẮT SỨC KHỎE HỆ THỐNG**")
st.sidebar.write(f"Artifact hợp lệ: {valid_art_count}/{total_art_count}")
st.sidebar.write(f"Module sẵn sàng: {valid_mod_count}/{total_mod_count}")

# ============================================================
# 4. TIÊU ĐỀ & KPI TỔNG QUAN TOÀN HỆ THỐNG
# ============================================================

st.title("ĐÁNH GIÁ HỆ THỐNG & THÔNG TIN TÁI LẬP")
st.markdown(
    """
    Tổng hợp kết quả kiểm chứng thực nghiệm xuyên suốt các câu hỏi nghiên cứu (RQ1–RQ4),
    trạng thái toàn vẹn của các tệp dữ liệu/mô hình và thông số tái lập toàn hệ thống.
    """
)

if valid_art_count < total_art_count or valid_mod_count < total_mod_count:
    st.warning(
        f"Phát hiện {total_art_count - valid_art_count} tệp dữ liệu/mô hình và "
        f"{total_mod_count - valid_mod_count} module cần kiểm tra tại mục Trạng thái hệ thống bên dưới."
    )

ref_date_display = str(rfm_meta.get("reference_date", "Chưa tìm thấy"))
selected_k_display = (
    str(int(customer_seg_df["ClusterID"].nunique()))
    if not customer_seg_df.empty and "ClusterID" in customer_seg_df.columns
    else "—"
)
test_hit_rate_display = "—"
if assoc_meta.get("evaluation_metrics", {}).get("test"):
    t_hr = float(assoc_meta["evaluation_metrics"]["test"].get("model_hit_rate", 0.0)) * 100
    test_hit_rate_display = f"{t_hr:.2f}%"

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card(
        "Trạng thái Artifact",
        f"{valid_art_count}/{total_art_count} sẵn sàng",
        "#E8F4EF" if valid_art_count == total_art_count else "#F8EAF0",
        "#315B4A" if valid_art_count == total_art_count else "#59394B",
    )
with k2:
    render_kpi_card(
        "Ngày tham chiếu RFM",
        ref_date_display,
        "#E8F1FC",
        "#263D59",
    )
with k3:
    render_kpi_card(
        "Số cụm K-Means đã chốt",
        f"K = {selected_k_display}",
        "#F8F1DF",
        "#66552E",
    )
with k4:
    render_kpi_card(
        "Hit Rate@5 độc lập (Test)",
        test_hit_rate_display,
        "#F1EAF7",
        "#514064",
    )

# ============================================================
# KHỐI 1: CHẤT LƯỢNG DỮ LIỆU TRƯỚC & SAU XỬ LÝ (TV1)
# ============================================================

st.subheader("1. CHẤT LƯỢNG DỮ LIỆU TRƯỚC VÀ SAU TIỀN XỬ LÝ (TV1)")

if quality_df.empty:
    st.warning("Chưa tìm thấy tệp `data_quality_summary.csv` của TV1.")
else:
    stage_labels = {
        "Before Cleaning": "1. Trước làm sạch (Dữ liệu gốc)",
        "After Cleaning - All Valid Transactions": "2. Sau làm sạch – Toàn bộ giao dịch hợp lệ (RQ1 & RQ3)",
        "After Cleaning - Transactions With CustomerID": "3. Sau làm sạch – Giao dịch có CustomerID (RQ2 & RQ4)",
    }
    q_show = quality_df.copy()
    q_show["StageVN"] = q_show["Stage"].map(lambda s: stage_labels.get(str(s), str(s)))

    c_q1, c_q2 = st.columns([1.15, 1])
    with c_q1:
        st.markdown("**Bảng đối chiếu chỉ số chất lượng dữ liệu**")
        q_table = q_show[
            [
                "StageVN",
                "Total_Rows",
                "Unique_Invoices",
                "Unique_Customers",
                "Unique_Products",
                "Missing_Values",
                "Duplicate_Rows",
                "Invalid_Quantity",
                "Invalid_UnitPrice",
                "Total_Revenue",
            ]
        ].rename(
            columns={
                "StageVN": "Giai đoạn",
                "Total_Rows": "Số dòng",
                "Unique_Invoices": "Số hóa đơn",
                "Unique_Customers": "Số khách hàng",
                "Unique_Products": "Số sản phẩm",
                "Missing_Values": "Ô thiếu (NaN)",
                "Duplicate_Rows": "Dòng trùng",
                "Invalid_Quantity": "Quantity <= 0",
                "Invalid_UnitPrice": "UnitPrice <= 0",
                "Total_Revenue": "Tổng doanh thu (£)",
            }
        )
        show_table(q_table)

    with c_q2:
        if not audit_df.empty and {"Processing_Step", "Rows_Removed"}.issubset(audit_df.columns):
            fig_audit = px.bar(
                audit_df.sort_values("Rows_Removed", ascending=True),
                x="Rows_Removed",
                y="Processing_Step",
                orientation="h",
                text="Rows_Removed",
                color_discrete_sequence=[PASTEL["pink"]],
                title="Số bản ghi bị loại qua từng quy tắc làm sạch",
                labels={
                    "Rows_Removed": "Số dòng bị loại",
                    "Processing_Step": "Bước xử lý",
                },
            )
            fig_audit.update_traces(
                textposition="outside",
                cliponaxis=False,
                marker_line_width=0,
            )
            max_removed = float(audit_df["Rows_Removed"].max()) if not audit_df.empty else 1.0
            fig_audit.update_xaxes(range=[0, max_removed * 1.22])
            style_chart(fig_audit, 360)
            show_chart(fig_audit)
        else:
            fig_funnel = px.bar(
                q_show,
                x="StageVN",
                y="Total_Rows",
                text="Total_Rows",
                color_discrete_sequence=[PASTEL["blue"]],
                title="Số lượng bản ghi qua các giai đoạn xử lý",
            )
            style_chart(fig_funnel, 360)
            show_chart(fig_funnel)

# ============================================================
# KHỐI 2: KẾT QUẢ PHÂN CỤM KHÁCH HÀNG RFM & K-MEANS (TV2)
# ============================================================

st.subheader("2. KẾT QUẢ PHÂN CỤM KHÁCH HÀNG RFM & K-MEANS (TV2)")

if cluster_eval_df.empty:
    st.warning("Chưa tìm thấy tệp `cluster_evaluation.csv` của TV2.")
else:
    col_e1, col_e2 = st.columns(2)
    with col_e1:
        fig_elbow = px.line(
            cluster_eval_df,
            x="K",
            y="Inertia",
            markers=True,
            color_discrete_sequence=[PASTEL["dark_blue"]],
            title="Đường cong Elbow (Inertia theo K)",
            labels={"K": "Số cụm K", "Inertia": "Inertia (WCSS)"},
        )
        fig_elbow.update_traces(line=dict(width=3), marker=dict(size=8))
        style_chart(fig_elbow, 360)
        show_chart(fig_elbow)

    with col_e2:
        fig_sil = px.line(
            cluster_eval_df,
            x="K",
            y="Silhouette",
            markers=True,
            color_discrete_sequence=[PASTEL["dark_purple"]],
            title="Điểm Silhouette Score theo K",
            labels={"K": "Số cụm K", "Silhouette": "Silhouette Score"},
        )
        fig_sil.update_traces(line=dict(width=3), marker=dict(size=8))
        style_chart(fig_sil, 360)
        show_chart(fig_sil)

    if not segment_prof_df.empty:
        st.markdown("**Quy mô, tỷ trọng doanh thu và trung vị RFM của các cụm đã chọn**")
        seg_table = segment_prof_df[
            [
                "ClusterID",
                "SegmentName",
                "CustomerCount",
                "CustomerPct",
                "RevenuePct",
                "Recency_Median",
                "Frequency_Median",
                "Monetary_Median",
            ]
        ].rename(
            columns={
                "SegmentName": "Tên phân khúc",
                "CustomerCount": "Số khách hàng",
                "CustomerPct": "% Khách hàng",
                "RevenuePct": "% Doanh thu",
                "Recency_Median": "Trung vị Recency (ngày)",
                "Frequency_Median": "Trung vị Frequency (đơn)",
                "Monetary_Median": "Trung vị Monetary (£)",
            }
        )
        show_table(seg_table)

# ============================================================
# KHỐI 3: ĐÁNH GIÁ LUẬT KẾT HỢP & SO SÁNH BASELINE (TV3)
# ============================================================

st.subheader("3. ĐÁNH GIÁ HỆ THỐNG GỢI Ý HIT RATE@N & ĐỐI CHIẾU BASELINE (TV3)")

if not assoc_meta:
    st.warning("Chưa tìm thấy tệp `models/association_rules_meta.json` của TV3.")
else:
    splits_info = assoc_meta.get("splits", {})
    multi_n = assoc_meta.get("multi_n_evaluation", {})

    split_rows = []
    for split_key, label_vn in [
        ("train", "Train (Huấn luyện luật & Baseline)"),
        ("validation", "Validation (Tinh chỉnh tham số)"),
        ("test", "Test (Đánh giá độc lập cuối cùng)"),
    ]:
        s_data = splits_info.get(split_key, {})
        if s_data:
            split_rows.append(
                {
                    "Tập dữ liệu": label_vn,
                    "Bắt đầu": s_data.get("start_date", "—"),
                    "Kết thúc": s_data.get("end_date", "—"),
                    "Tổng số hóa đơn": f"{int(s_data.get('total_invoices', 0)):,}",
                    "Hóa đơn đánh giá (>= 2 SP)": f"{int(s_data.get('eligible_invoices_ge2', 0)):,}",
                }
            )

    if split_rows:
        st.markdown("**Mốc thời gian chia tập dữ liệu giỏ hàng (Không rò rỉ dữ liệu tương lai)**")
        show_table(pd.DataFrame(split_rows))

    eval_records = []
    for split_key, split_label in [("validation", "Validation"), ("test", "Test")]:
        for item in multi_n.get(split_key, []):
            n_val = int(item.get("N", 5))
            m_hr = float(item.get("model_hit_rate", 0.0)) * 100
            b_hr = float(item.get("baseline_hit_rate", 0.0)) * 100
            eval_records.append(
                {
                    "Tập đánh giá": split_label,
                    "Top-N": f"Top-{n_val}",
                    "N_num": n_val,
                    "Số hóa đơn (M)": int(item.get("eligible_invoices", 0)),
                    "Model Hits": int(item.get("model_hits", 0)),
                    "Baseline Hits": int(item.get("baseline_hits", 0)),
                    "Model Hit Rate (%)": round(m_hr, 2),
                    "Baseline Hit Rate (%)": round(b_hr, 2),
                    "Độ phủ gợi ý (%)": round(float(item.get("coverage_rate", 0.0)) * 100, 2),
                    "Gấp lần Baseline": round(m_hr / b_hr, 2) if b_hr > 0 else None,
                }
            )

    if eval_records:
        eval_summary_df = pd.DataFrame(eval_records)
        c_r1, c_r2 = st.columns([1.15, 1])
        with c_r1:
            st.markdown("**Bảng tổng hợp Hit Rate@N giữa Mô hình FP-Growth và Baseline Bán chạy**")
            show_table(eval_summary_df.drop(columns=["N_num"]))

        with c_r2:
            plot_long = eval_summary_df.melt(
                id_vars=["Tập đánh giá", "Top-N"],
                value_vars=["Model Hit Rate (%)", "Baseline Hit Rate (%)"],
                var_name="Phương pháp",
                value_name="Hit Rate (%)",
            )
            plot_long["Nhóm"] = plot_long["Tập đánh giá"] + " - " + plot_long["Top-N"]
            fig_hr = px.bar(
                plot_long,
                x="Nhóm",
                y="Hit Rate (%)",
                color="Phương pháp",
                barmode="group",
                text="Hit Rate (%)",
                color_discrete_map={
                    "Model Hit Rate (%)": PASTEL["blue"],
                    "Baseline Hit Rate (%)": PASTEL["pink"],
                },
                title="Đối chiếu Hit Rate@N trên Validation và Test",
            )
            fig_hr.update_traces(textposition="outside", marker_line_width=0)
            fig_hr.update_layout(legend=dict(orientation="h", y=-0.25), xaxis_title="")
            style_chart(fig_hr, 380)
            show_chart(fig_hr)

# ============================================================
# KHỐI 4: TRẠNG THÁI HỆ THỐNG (HEALTH CHECK ARTIFACT & MODULE)
# ============================================================

st.subheader("4. TRẠNG THÁI HỆ THỐNG (KIỂM TRA TỆP DỮ LIỆU, MÔ HÌNH & MODULE)")

tab_art, tab_mod = st.tabs(
    [
        f"Tệp Dữ liệu & Mô hình ({valid_art_count}/{total_art_count})",
        f"Module Python trong src/ ({valid_mod_count}/{total_mod_count})",
    ]
)

with tab_art:
    filtered_art = artifacts_df[artifacts_df["Phụ trách"].isin(selected_owners)].copy()
    if only_issues:
        filtered_art = filtered_art[~filtered_art["Hợp lệ"]].copy()

    if filtered_art.empty:
        st.success("Không có tệp nào bị thiếu hoặc lỗi theo bộ lọc hiện tại.")
    else:
        show_table(filtered_art.drop(columns=["Hợp lệ"]))

with tab_mod:
    show_table(modules_df.drop(columns=["Hợp lệ"]))

# ============================================================
# KHỐI 5: THÔNG TIN TÁI LẬP & NHẬT KÝ PIPELINE
# ============================================================

st.subheader("5. THÔNG TIN TÁI LẬP THỰC NGHIỆM & NHẬT KÝ PIPELINE")

hp_info = assoc_meta.get("selected_hyperparameters", {})
art_counts = assoc_meta.get("artifact_counts", {})
env_versions = get_environment_versions()

repro_left, repro_right = st.columns(2)

with repro_left:
    st.markdown("**Tham số cố định & Cấu hình mô hình**")
    repro_params = pd.DataFrame(
        [
            {"Thông số": "Hạt giống ngẫu nhiên (random_state)", "Giá trị": str(assoc_meta.get("random_state", RANDOM_STATE))},
            {"Thông số": "Ngày tham chiếu RFM (reference_date)", "Giá trị": ref_date_display},
            {"Thông số": "Phạm vi dữ liệu RFM", "Giá trị": f"{rfm_meta.get('data_start', '—')} -> {rfm_meta.get('data_end', '—')}"},
            {"Thông số": "Số cụm K-Means", "Giá trị": f"K = {selected_k_display} (log1p + StandardScaler)"},
            {"Thông số": "Thuật toán luật kết hợp", "Giá trị": str(assoc_meta.get("algorithm", "FP-Growth"))},
            {
                "Thông số": "Ngưỡng FP-Growth đã chốt",
                "Giá trị": (
                    f"min_support={hp_info.get('min_support', '—')}, "
                    f"min_confidence={hp_info.get('min_confidence', '—')}, "
                    f"min_lift={hp_info.get('min_lift', '—')}, "
                    f"max_len={hp_info.get('max_len', '—')}"
                ),
            },
            {"Thông số": "Chiến lược xếp hạng gợi ý", "Giá trị": str(hp_info.get("ranking_strategy", "—"))},
            {
                "Thông số": "Quy mô tập luật & danh mục",
                "Giá trị": (
                    f"{art_counts.get('frequent_itemsets', 0):,} tập phổ biến | "
                    f"{art_counts.get('association_rules', 0):,} luật | "
                    f"{art_counts.get('product_catalog', 0):,} mã SP"
                ),
            },
        ]
    )
    show_table(repro_params)

with repro_right:
    st.markdown("**Phiên bản môi trường thực thi hiện tại**")
    env_df = pd.DataFrame(
        [{"Thành phần": k, "Phiên bản": v} for k, v in env_versions.items()]
    )
    show_table(env_df)

with st.expander("📄 Xem nhật ký chạy Pipeline gần nhất (`outputs/pipeline.log`)", expanded=False):
    if PIPELINE_LOG_PATH.exists():
        try:
            log_lines = PIPELINE_LOG_PATH.read_text(encoding="utf-8").splitlines()
            tail_text = "\n".join(log_lines[-60:])
            st.code(tail_text or "(Tệp nhật ký đang rỗng)", language="text")
        except OSError as exc:
            st.warning(f"Không thể đọc tệp nhật ký: {exc}")
    else:
        st.info(
            "Chưa có tệp `outputs/pipeline.log`. Chạy lệnh `python -m src.pipeline` tại thư mục dự án để tạo nhật ký."
        )

st.caption("Nguồn dữ liệu: UCI Online Retail — Trang Đánh giá & Giám sát Hệ thống (TV5).")
