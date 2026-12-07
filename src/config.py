"""
src/config.py
Cấu hình đường dẫn tương đối, hằng số dùng chung và danh mục artifact toàn hệ thống (TV5).
Giữ nguyên đầy đủ các tên biến mà module của TV1–TV4 đang import.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List

# ============================================================
# 1. THƯ MỤC GỐC VÀ CÁC THƯ MỤC CON CHUẨN
# ============================================================

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent

DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"
PROCESSED_DIR: Path = DATA_DIR / "processed"

MODELS_DIR: Path = PROJECT_ROOT / "models"
MODEL_DIR: Path = MODELS_DIR  # Bí danh tương thích ngược cho Trang 3 & TV2

OUTPUT_DIR: Path = PROJECT_ROOT / "outputs"
FIGURES_DIR: Path = OUTPUT_DIR / "figures"
TABLES_DIR: Path = OUTPUT_DIR / "tables"

PAGES_DIR: Path = PROJECT_ROOT / "pages"
SRC_DIR: Path = PROJECT_ROOT / "src"
TESTS_DIR: Path = PROJECT_ROOT / "tests"
DOCS_DIR: Path = PROJECT_ROOT / "docs"
NOTEBOOKS_DIR: Path = PROJECT_ROOT / "notebooks"

# ============================================================
# 2. HẰNG SỐ HỆ THỐNG DÙNG CHUNG
# ============================================================

RANDOM_STATE: int = 42
CSV_ENCODING: str = "utf-8-sig"

# ============================================================
# 3. ĐƯỜNG DẪN DỮ LIỆU, MÔ HÌNH VÀ NHẬT KÝ PIPELINE
# ============================================================

RAW_EXCEL_PATH: Path = RAW_DIR / "Online Retail.xlsx"

# Các biến giữ nguyên tên để tương thích với src/analytics.py
CLEANED_DATA_PATH: Path = PROCESSED_DIR / "cleaned_retail.parquet"
CLEANED_CUSTOMER_DATA_PATH: Path = PROCESSED_DIR / "cleaned_customer_retail.parquet"

# Đường dẫn metadata và nhật ký thực thi
RFM_METADATA_PATH: Path = MODELS_DIR / "rfm_metadata.json"
RFM_METADATA_FALLBACK_PATH: Path = PROCESSED_DIR / "rfm_metadata.json"
ASSOC_RULES_META_PATH: Path = MODELS_DIR / "association_rules_meta.json"

PIPELINE_LOG_PATH: Path = OUTPUT_DIR / "pipeline.log"


def resolve_existing_path(*candidates: Path) -> Path:
    """
    Trả về đường dẫn đầu tiên tồn tại trong danh sách ứng viên;
    nếu chưa tệp nào tồn tại, trả về ứng viên đầu tiên (đường dẫn chuẩn).
    """
    if not candidates:
        raise ValueError("Cần truyền ít nhất một đường dẫn ứng viên.")
    for path in candidates:
        if path.exists():
            return path
    return candidates[0]


# ============================================================
# 4. DANH MỤC ARTIFACT & MODULE CẦN KIỂM TRA TRÊN TRANG 5 & PIPELINE
# ============================================================

EXPECTED_ARTIFACTS: List[Dict[str, object]] = [
    # TV1
    {
        "owner": "TV1",
        "name": "cleaned_retail.parquet",
        "kind": "Parquet",
        "paths": [CLEANED_DATA_PATH],
        "description": "Toàn bộ giao dịch hợp lệ phục vụ RQ1 & RQ3",
    },
    {
        "owner": "TV1",
        "name": "cleaned_customer_retail.parquet",
        "kind": "Parquet",
        "paths": [CLEANED_CUSTOMER_DATA_PATH],
        "description": "Giao dịch hợp lệ có CustomerID phục vụ RQ2 & RQ4",
    },
    {
        "owner": "TV1",
        "name": "data_quality_summary.csv",
        "kind": "CSV",
        "paths": [
            PROCESSED_DIR / "data_quality_summary.csv",
            TABLES_DIR / "data_quality_summary.csv",
        ],
        "description": "Thống kê chất lượng dữ liệu trước và sau xử lý",
    },
    # TV2
    {
        "owner": "TV2",
        "name": "customer_rfm.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "customer_rfm.csv"],
        "description": "Bảng chỉ số Recency, Frequency, Monetary từng khách hàng",
    },
    {
        "owner": "TV2",
        "name": "customer_segments.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "customer_segments.csv"],
        "description": "Kết quả phân cụm K-Means và SegmentName",
    },
    {
        "owner": "TV2",
        "name": "customer_rfm_quantile.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "customer_rfm_quantile.csv"],
        "description": "Kết quả phân khúc RFM theo phân vị Quantile",
    },
    {
        "owner": "TV2",
        "name": "cluster_evaluation.csv",
        "kind": "CSV",
        "paths": [
            PROCESSED_DIR / "cluster_evaluation.csv",
            TABLES_DIR / "cluster_evaluation.csv",
        ],
        "description": "Kết quả đánh giá Inertia (Elbow) và Silhouette theo K",
    },
    {
        "owner": "TV2",
        "name": "rfm_scaler.pkl",
        "kind": "PKL",
        "paths": [MODELS_DIR / "rfm_scaler.pkl"],
        "description": "Bộ chuẩn hóa StandardScaler cho đặc trưng log1p(RFM)",
    },
    {
        "owner": "TV2",
        "name": "kmeans_model.pkl",
        "kind": "PKL",
        "paths": [MODELS_DIR / "kmeans_model.pkl"],
        "description": "Mô hình phân cụm K-Means đã huấn luyện",
    },
    {
        "owner": "TV2",
        "name": "rfm_metadata.json",
        "kind": "JSON",
        "paths": [RFM_METADATA_PATH, RFM_METADATA_FALLBACK_PATH],
        "description": "Metadata lưu ReferenceDate và phạm vi dữ liệu RFM",
    },
    # TV3
    {
        "owner": "TV3",
        "name": "product_catalog.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "product_catalog.csv"],
        "description": "Danh mục ánh xạ StockCode - Description - DisplayLabel",
    },
    {
        "owner": "TV3",
        "name": "frequent_itemsets.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "frequent_itemsets.csv"],
        "description": "Tập mục phổ biến khai phá bằng FP-Growth trên tập Train",
    },
    {
        "owner": "TV3",
        "name": "association_rules.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "association_rules.csv"],
        "description": "Tập luật kết hợp đã lọc theo Support, Confidence, Lift",
    },
    {
        "owner": "TV3",
        "name": "popular_items.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "popular_items.csv"],
        "description": "Danh sách sản phẩm bán chạy nhất trên Train (Baseline)",
    },
    {
        "owner": "TV3",
        "name": "train_baskets.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "train_baskets.csv"],
        "description": "Dữ liệu giỏ hàng tập Train",
    },
    {
        "owner": "TV3",
        "name": "validation_baskets.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "validation_baskets.csv"],
        "description": "Dữ liệu giỏ hàng tập Validation",
    },
    {
        "owner": "TV3",
        "name": "test_baskets.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "test_baskets.csv"],
        "description": "Dữ liệu giỏ hàng tập Test",
    },
    {
        "owner": "TV3",
        "name": "recommendation_evaluation.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "recommendation_evaluation.csv"],
        "description": "Kết quả đánh giá cố định Hit Rate@N và đối chiếu Baseline",
    },
    {
        "owner": "TV3",
        "name": "association_rules_meta.json",
        "kind": "JSON",
        "paths": [ASSOC_RULES_META_PATH],
        "description": "Mốc thời gian chia tập, siêu tham số và kết quả Hit Rate@N",
    },
    # TV4
    {
        "owner": "TV4",
        "name": "segment_profiles.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "segment_profiles.csv"],
        "description": "Hồ sơ định lượng RFM và tỷ trọng doanh thu từng phân khúc",
    },
    {
        "owner": "TV4",
        "name": "business_strategy.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "business_strategy.csv"],
        "description": "Mục tiêu và chiến lược chăm sóc theo phân khúc",
    },
    {
        "owner": "TV4",
        "name": "priority_customers.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "priority_customers.csv"],
        "description": "Danh sách khách hàng ưu tiên kèm lý do và hành động",
    },
    {
        "owner": "TV4",
        "name": "strategy_evaluation.csv",
        "kind": "CSV",
        "paths": [PROCESSED_DIR / "strategy_evaluation.csv"],
        "description": "Bảng đánh giá độ nhạy ngưỡng Recency lựa chọn khách ưu tiên",
    },
]

EXPECTED_MODULES: List[Dict[str, str]] = [
    {"owner": "TV5", "module": "src.config", "file": "src/config.py"},
    {"owner": "TV1", "module": "src.preprocessing", "file": "src/preprocessing.py"},
    {"owner": "TV1", "module": "src.analytics", "file": "src/analytics.py"},
    {"owner": "TV2", "module": "src.segmentation", "file": "src/segmentation.py"},
    {"owner": "TV3", "module": "src.recommendation", "file": "src/recommendation.py"},
    {"owner": "TV4", "module": "src.business_strategy", "file": "src/business_strategy.py"},
    {"owner": "TV5", "module": "src.pipeline", "file": "src/pipeline.py"},
]
