
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


# Xác định thư mục gốc của dự án
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Đường dẫn mô hình
MODEL_DIR = PROJECT_ROOT / "models"
SCALER_PATH = MODEL_DIR / "rfm_scaler.pkl"
MODEL_PATH = MODEL_DIR / "kmeans_model.pkl"

# Thứ tự đặc trưng phải thống nhất với notebook huấn luyện
RFM_FEATURES = ["Recency", "Frequency", "Monetary"]

# Tên phân khúc tương ứng với nhãn K-Means
SEGMENT_NAME_MAP = {
    0: "Khách hàng giá trị cao",
    1: "Khách hàng ít hoạt động",
    2: "Khách hàng tiềm năng"
}


def load_segmentation_model():
    """
    Tải scaler và mô hình K-Means đã huấn luyện.
    """
    if not SCALER_PATH.exists():
        raise FileNotFoundError(
            f"Không tìm thấy scaler: {SCALER_PATH}"
        )

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Không tìm thấy mô hình: {MODEL_PATH}"
        )

    scaler = joblib.load(SCALER_PATH)
    model = joblib.load(MODEL_PATH)

    return scaler, model


def segment_customers(rfm_df):
    """
    Phân cụm khách hàng dựa trên ba đặc trưng RFM.

    Input:
        DataFrame chứa Recency, Frequency, Monetary.

    Output:
        DataFrame ban đầu có thêm ClusterID và SegmentName.
    """
    if not isinstance(rfm_df, pd.DataFrame):
        raise TypeError(
            "Đầu vào phải là pandas DataFrame."
        )

    if rfm_df.empty:
        raise ValueError(
            "Dữ liệu đầu vào không được rỗng."
        )

    missing_columns = [
        col for col in RFM_FEATURES
        if col not in rfm_df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Thiếu các cột RFM: {missing_columns}"
        )

    result = rfm_df.copy()

    # Chuyển các đặc trưng RFM về dạng số
    features = result[RFM_FEATURES].apply(
        pd.to_numeric,
        errors="coerce"
    )

    if features.isna().any().any():
        raise ValueError(
            "Dữ liệu RFM có giá trị thiếu hoặc không hợp lệ."
        )

    if not np.isfinite(features.to_numpy()).all():
        raise ValueError(
            "Dữ liệu RFM chứa giá trị vô hạn."
        )

    if (features < 0).any().any():
        raise ValueError(
            "Các giá trị RFM không được âm."
        )

    # Biến đổi log1p giống quy trình huấn luyện
    features_log = np.log1p(features)

    # Tải scaler và mô hình
    scaler, model = load_segmentation_model()

    # Chuẩn hóa dữ liệu
    features_scaled_array = scaler.transform(features_log)

    # Giữ tên đặc trưng để thống nhất với dữ liệu huấn luyện
    features_scaled = pd.DataFrame(
        features_scaled_array,
        columns=RFM_FEATURES,
        index=result.index
    )

    # Dự đoán cụm
    result["ClusterID"] = model.predict(features_scaled)

    # Gán tên phân khúc
    result["SegmentName"] = (
        result["ClusterID"].map(SEGMENT_NAME_MAP)
    )

    if result["SegmentName"].isna().any():
        raise ValueError(
            "Có ClusterID chưa được khai báo tên phân khúc. "
            "Hãy kiểm tra số cụm và SEGMENT_NAME_MAP."
        )

    return result
