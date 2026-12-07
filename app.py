"""Retail Intelligence — điểm vào của giao diện tích hợp TV5."""

from pathlib import Path
import streamlit as st
from services.store import read
from src.business_strategy import normalize_customer_id
import pandas as pd

st.set_page_config(
    page_title="Retail Intelligence Platform",
    page_icon=":material/monitoring:",
    layout="wide",
)
st.html(Path(__file__).parent / "components/platform.css")
routes = [
    ("overview", "Tổng quan", "grid_view", "1_Tong_quan"),
    ("segmentation", "Khách hàng", "group", "2_Phan_khuc_khach_hang"),
    ("recommendation", "Gợi ý sản phẩm", "shopping_cart", "3_Goi_y_san_pham"),
    ("strategy", "Chiến lược", "track_changes", "4_Chien_luoc_kinh_doanh"),
    ("evaluation", "Đánh giá hệ thống", "monitoring", "5_Danh_gia_he_thong"),
]
pages = [
    st.Page(
        f"views/{f}.py", title=t, icon=f":material/{i}:", url_path=url, default=j == 0
    )
    for j, (f, t, i, url) in enumerate(routes)
]
active = st.navigation(pages, position="hidden")
with st.sidebar:
    st.html(
        '<div class="brand"><div class="mark"><i></i><i></i><i></i></div><div>Retail Intelligence<br><small>PLATFORM</small></div></div><div class="eyebrow">ĐIỀU HƯỚNG</div>'
    )
    for page in pages:
        st.page_link(page, width="stretch")
    st.divider()
    st.html('<div class="eyebrow">BỘ LỌC</div>')
try:
    meta = read("rfm_metadata.json")
    period = " – ".join(
        pd.Timestamp(meta[k]).strftime("%d/%m/%Y") for k in ["data_start", "data_end"]
    )
except (OSError, ValueError, KeyError):
    period = "UCI Online Retail"
st.html(
    f'<div class="rail"><span>Retail Intelligence　 /　 <b>{active.title}</b></span><span>{period}</span></div>'
)
try:
    active.run()
except (OSError, ValueError, KeyError, pd.errors.ParserError):
    import logging

    logging.exception("Lỗi tải dữ liệu %s", active.title)
    st.error(
        "Không thể đọc dữ liệu của trang này. Hãy kiểm tra tệp và cấu trúc cột ở mục Đánh giá hệ thống."
    )
with st.sidebar:
    st.divider()
    with st.expander("Tra cứu nhanh hồ sơ 360°"):
        quick = st.text_input("CustomerID cần xem", key="quick_id")
        if st.button("Mở hồ sơ 360°"):
            cid = normalize_customer_id(quick)
            if cid:
                st.session_state.pending_customer = cid
                st.switch_page(pages[3])
            else:
                st.warning("Vui lòng nhập mã khách hàng.")
    st.caption("UCI Online Retail · Dữ liệu lịch sử")
