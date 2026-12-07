"""TV5 · Trang 5 sử dụng thành phần chung của TV5."""
import pandas as pd
import plotly.express as px
import streamlit as st
from src.pipeline import inspect_artifacts, inspect_modules, get_environment_versions
from src.config import PIPELINE_LOG_PATH, TABLES_DIR, PROJECT_ROOT
from services.store import read, csv, metadata
from components.ui import (
    title,
    cards,
    pct,
    fmt,
    tabs,
    panel,
    table,
    chart,
    clusters,
    BLUE,
    NAVY,
    reset,
)


@st.cache_data(ttl=180, show_spinner="Kiểm tra tệp và module…")
def inspect_all():
    return inspect_artifacts(), inspect_modules()


def summary():
    try:
        n = csv("customer_segments").ClusterID.nunique()
        score = csv("cluster_evaluation").set_index("K").loc[n, "Silhouette"]
        return f"K = {n}", "Silhouette " + fmt(score, 4)
    except (KeyError, OSError, ValueError):
        return "—", "Thiếu dữ liệu cụm"


def hit_summary():
    try:
        test = metadata()["evaluation_metrics"]["test"]
        return (
            f"Hit Rate@{test['N']}",
            pct(test["model_hit_rate"] * 100),
            "Test · Baseline " + pct(test["baseline_hit_rate"] * 100),
        )
    except (KeyError, OSError, ValueError):
        return "Hit Rate", "—", "Thiếu dữ liệu đánh giá"


title(
    "Đánh giá hệ thống",
    "Đối chiếu kết quả thực nghiệm và kiểm tra khả năng tái lập của hệ thống.",
)
if st.sidebar.button("Kiểm tra lại", icon=":material/refresh:", width="stretch"):
    inspect_all.clear()
art, mods = inspect_all()
owners = st.sidebar.multiselect(
    "Nhóm phụ trách",
    sorted(set(art["Phụ trách"]) | set(mods["Phụ trách"])),
    placeholder="Tất cả thành viên",
    key="owners",
)
errors = st.sidebar.checkbox("Chỉ hiện mục có lỗi", key="errors")
reset("owners", "errors")


def filtered(df):
    if owners:
        df = df[df["Phụ trách"].isin(owners)]
    if errors:
        df = df[~df["Hợp lệ"]]
    return df


def total(df):
    return f"{df['Hợp lệ'].sum()} / {len(df)}"


cards(
    ("Tệp đầu ra", total(art), "Đọc được khi kiểm tra"),
    ("Module Python", total(mods), "Nạp thành công"),
    ("Số cụm đã chọn", *summary()),
    hit_summary(),
)
bad = not (art["Hợp lệ"].all() and mods["Hợp lệ"].all())
if bad:
    st.warning("Có tệp hoặc module cần kiểm tra trong mục Hệ thống & tái lập.")
a, b, c, d = tabs(
    "Chất lượng dữ liệu|Phân cụm|Hệ gợi ý|Hệ thống & tái lập",
    "evaluation_tab",
    "Hệ thống & tái lập"
    if bad and "evaluation_tab" not in st.session_state
    else ("Hệ gợi ý" if "evaluation_tab" not in st.session_state else None),
)
if a.open:
    with a, panel("quality"):
        st.subheader("Chất lượng dữ liệu trước và sau làm sạch")
        table(csv("data_quality_summary"))
        audit = read("preprocessing_audit.csv", TABLES_DIR)
        chart(
            px.bar(
                audit,
                x="Rows_Removed",
                y="Processing_Step",
                orientation="h",
                color_discrete_sequence=[BLUE],
            ),
            330,
        )
        table(audit)
elif b.open:
    with b:
        clusters()
elif c.open:
    with c:
        m = metadata()
        l, r = st.columns(2)
        with l, panel("hit"):
            st.subheader("Hit Rate theo Top-N trên tập Test")
            test = pd.DataFrame(m["multi_n_evaluation"]["test"])
            test["Top"] = "Top " + test.N.astype(str)
            test["Luật kết hợp"] = test.model_hit_rate * 100
            test["Baseline bán chạy"] = test.baseline_hit_rate * 100
            fig = px.bar(
                test,
                y="Top",
                x=["Luật kết hợp", "Baseline bán chạy"],
                orientation="h",
                barmode="group",
                color_discrete_sequence=[BLUE, NAVY],
            )
            fig.update_traces(
                texttemplate="%{x:.2f}%", textposition="outside", cliponaxis=False
            )
            fig.update_xaxes(
                range=[0, test["Luật kết hợp"].max() * 1.35], visible=False
            )
            fig.update_yaxes(autorange="reversed")
            fig.update_layout(legend_title_text="")
            chart(fig, 228)
        with r, panel("split"):
            st.subheader("Phân chia dữ liệu")
            split = pd.DataFrame(m["splits"]).T.reset_index()
            for k in ["start_date", "end_date"]:
                split[k] = pd.to_datetime(split[k]).dt.strftime("%d/%m/%Y")
            table(
                split.iloc[:, :4].set_axis(
                    ["Tập", "Từ ngày", "Đến ngày", "Hóa đơn"], axis=1
                )
            )
            st.caption("Chỉ đánh giá hóa đơn có từ 2 sản phẩm khác nhau.")
        with panel("compare"):
            st.subheader(f"Đối chiếu kết quả tại Top {m['top_n']}")
            rows = []
            for split, values in m["multi_n_evaluation"].items():
                for v in values:
                    rows.append(
                        [
                            split.capitalize(),
                            v["N"],
                            v["eligible_invoices"],
                            v["model_hits"],
                            pct(v["model_hit_rate"] * 100),
                            v["baseline_hits"],
                            pct(v["baseline_hit_rate"] * 100),
                        ]
                    )
            df = pd.DataFrame(
                rows,
                columns=[
                    "Tập",
                    "Top",
                    "Đủ điều kiện",
                    "Mô hình trúng",
                    "Hit Rate",
                    "Baseline trúng",
                    "Baseline",
                ],
            )
            table(df[df.Top == m["top_n"]])
            st.caption(
                "Hai phương pháp dự đoán cùng một sản phẩm bị ẩn trên mỗi hóa đơn. Không có luật phù hợp được tính là trượt."
            )
            with st.expander("So sánh Validation và Test ở mọi mức Top-N"):
                table(df)
else:
    with d:
        st.subheader("Tệp dữ liệu và mô hình")
        table(filtered(art))
        st.subheader("Module Python")
        table(filtered(mods))
        with st.expander("Thông tin tái lập và phiên bản thư viện"):
            st.json(get_environment_versions())
            st.json(read("rfm_metadata.json"))
            m = metadata()
            st.json(
                {
                    k: m[k]
                    for k in [
                        "algorithm",
                        "random_state",
                        "splits",
                        "selected_hyperparameters",
                        "hidden_product_seed_strategy",
                    ]
                }
            )
        with st.expander("Nhật ký pipeline"):
            if PIPELINE_LOG_PATH.exists():
                st.code(
                    PIPELINE_LOG_PATH.read_text(encoding="utf-8", errors="replace")[
                        -9000:
                    ].replace(str(PROJECT_ROOT), "[project]"),
                    language=None,
                )
            else:
                st.info("Bản triển khai không kèm nhật ký cục bộ.")
