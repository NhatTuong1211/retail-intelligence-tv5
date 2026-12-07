
from pathlib import Path
import pandas as pd


# ============================================================
# 1. KHAI BÁO ĐƯỜNG DẪN
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_FILE = PROJECT_ROOT / "data" / "raw" / "Online Retail.xlsx"

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# Bộ dữ liệu dùng cho RQ1 và RQ3: giữ giao dịch hợp lệ,
# kể cả những giao dịch không có CustomerID.
RETAIL_PARQUET = PROCESSED_DIR / "cleaned_retail.parquet"
RETAIL_CSV = PROCESSED_DIR / "cleaned_retail.csv"

# Bộ dữ liệu dùng cho RQ2: chỉ giữ giao dịch có CustomerID.
CUSTOMER_RETAIL_PARQUET = (
    PROCESSED_DIR / "cleaned_customer_retail.parquet"
)
CUSTOMER_RETAIL_CSV = (
    PROCESSED_DIR / "cleaned_customer_retail.csv"
)

OUTPUT_TABLE_DIR = PROJECT_ROOT / "outputs" / "tables"

AUDIT_FILE = OUTPUT_TABLE_DIR / "preprocessing_audit.csv"
QUALITY_FILE = OUTPUT_TABLE_DIR / "data_quality_summary.csv"


# Các cột cần có trong dữ liệu gốc
REQUIRED_COLUMNS = [
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country"
]

# Các mã không đại diện cho sản phẩm bán thông thường
EXCLUDED_STOCK_CODES = {
    "POST",
    "D",
    "M",
    "BANK CHARGES",
    "AMAZONFEE",
    "CRUK",
    "S",
    "DOT"
}


# ============================================================
# 2. KIỂM TRA DỮ LIỆU ĐẦU VÀO
# ============================================================

def validate_input_data(df):
    missing_columns = [
        col for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Dữ liệu thiếu các cột bắt buộc: {missing_columns}"
        )

    if df.empty:
        raise ValueError("Dữ liệu đầu vào không có bản ghi.")

    print("Kiểm tra cấu trúc dữ liệu: ĐẠT")


# ============================================================
# 3. THỐNG KÊ CHẤT LƯỢNG DỮ LIỆU
# ============================================================

def get_data_quality_summary(df, stage):
    return {
        "Stage": stage,
        "Total_Rows": len(df),
        "Total_Columns": len(df.columns),
        "Unique_Customers": df["CustomerID"].nunique(),
        "Unique_Invoices": df["InvoiceNo"].nunique(),
        "Unique_Products": df["StockCode"].nunique(),
        "Missing_Values": int(df.isna().sum().sum()),
        "Duplicate_Rows": int(df.duplicated().sum()),
        "Invalid_Quantity": int((df["Quantity"] <= 0).sum()),
        "Invalid_UnitPrice": int((df["UnitPrice"] <= 0).sum()),
        "Total_Revenue": (
            round(df["Revenue"].sum(), 2)
            if "Revenue" in df.columns else None
        )
    }


# ============================================================
# 4. HÀM GHI NHẬT KÝ
# ============================================================

def add_audit(audit, step, before, after):
    audit.append({
        "Processing_Step": step,
        "Rows_Before": before,
        "Rows_After": after,
        "Rows_Removed": before - after
    })


# ============================================================
# 5. HÀM TIỀN XỬ LÝ
# ============================================================

def preprocess_data():

    print("\n========== BẮT ĐẦU TIỀN XỬ LÝ ==========")

    # --------------------------------------------------------
    # 5.1. Đọc dữ liệu
    # --------------------------------------------------------

    if not RAW_FILE.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file dữ liệu: {RAW_FILE}"
        )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_TABLE_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_excel(
        RAW_FILE,
        engine="openpyxl"
    )

    validate_input_data(df)

    initial_rows = len(df)

    print("Số dòng ban đầu:", initial_rows)
    print("Số cột ban đầu:", len(df.columns))

    quality_before = get_data_quality_summary(
        df,
        "Before Cleaning"
    )

    audit = []

    # --------------------------------------------------------
    # 5.2. Loại bỏ bản ghi trùng lặp
    # --------------------------------------------------------

    before = len(df)

    df = df.drop_duplicates().copy()

    add_audit(
        audit,
        "Loại bỏ dòng trùng",
        before,
        len(df)
    )

    # --------------------------------------------------------
    # 5.3. Chuẩn hóa InvoiceNo và StockCode
    # --------------------------------------------------------

    df["InvoiceNo"] = (
        df["InvoiceNo"].astype("string").str.strip()
    )

    df["StockCode"] = (
        df["StockCode"].astype("string").str.strip()
    )

    # --------------------------------------------------------
    # 5.4. Loại hóa đơn hủy
    # --------------------------------------------------------

    before = len(df)

    cancelled = df["InvoiceNo"].str.startswith(
        "C",
        na=False
    )

    df = df.loc[~cancelled].copy()

    add_audit(
        audit,
        "Loại bỏ hóa đơn hủy",
        before,
        len(df)
    )

    # --------------------------------------------------------
    # 5.5. Loại bản ghi thiếu InvoiceNo hoặc StockCode
    # --------------------------------------------------------

    before = len(df)

    df = df.dropna(
        subset=["InvoiceNo", "StockCode"]
    ).copy()

    df = df[
        (df["InvoiceNo"] != "") &
        (df["StockCode"] != "")
    ].copy()

    add_audit(
        audit,
        "Loại bỏ thiếu InvoiceNo/StockCode",
        before,
        len(df)
    )

    # --------------------------------------------------------
    # 5.6. Loại mã phí và mã điều chỉnh nội bộ
    # --------------------------------------------------------

    before = len(df)

    stock_code_normalized = (
        df["StockCode"].str.upper().str.strip()
    )

    df = df.loc[
        ~stock_code_normalized.isin(EXCLUDED_STOCK_CODES)
    ].copy()

    add_audit(
        audit,
        "Loại bỏ mã phí và điều chỉnh nội bộ",
        before,
        len(df)
    )

    # --------------------------------------------------------
    # 5.7. Chuẩn hóa Quantity và UnitPrice
    # --------------------------------------------------------

    df["Quantity"] = pd.to_numeric(
        df["Quantity"],
        errors="coerce"
    )

    df["UnitPrice"] = pd.to_numeric(
        df["UnitPrice"],
        errors="coerce"
    )

    before = len(df)

    df = df.dropna(
        subset=["Quantity", "UnitPrice"]
    ).copy()

    df = df[
        (df["Quantity"] > 0) &
        (df["UnitPrice"] > 0)
    ].copy()

    add_audit(
        audit,
        "Loại Quantity/UnitPrice không hợp lệ",
        before,
        len(df)
    )

    # --------------------------------------------------------
    # 5.8. Chuẩn hóa InvoiceDate
    # --------------------------------------------------------

    before = len(df)

    df["InvoiceDate"] = pd.to_datetime(
        df["InvoiceDate"],
        errors="coerce"
    )

    df = df.dropna(
        subset=["InvoiceDate"]
    ).copy()

    add_audit(
        audit,
        "Loại InvoiceDate không hợp lệ",
        before,
        len(df)
    )

    # --------------------------------------------------------
    # 5.9. Chuẩn hóa CustomerID thành chuỗi
    # --------------------------------------------------------

    customer_numeric = pd.to_numeric(
        df["CustomerID"],
        errors="coerce"
    )

    df["CustomerID"] = (
        customer_numeric
        .astype("Int64")
        .astype("string")
    )

    # Lưu ý:
    # Không loại bỏ CustomerID thiếu khỏi df.
    # Các giao dịch này vẫn được giữ trong cleaned_retail.

    # --------------------------------------------------------
    # 5.10. Tạo cột Revenue
    # --------------------------------------------------------

    df["Revenue"] = (
        df["Quantity"] * df["UnitPrice"]
    )

    # --------------------------------------------------------
    # 5.11. Sắp xếp dữ liệu
    # --------------------------------------------------------

    df = df.sort_values(
        by=["InvoiceDate", "InvoiceNo"]
    ).reset_index(drop=True)

    if df.empty:
        raise ValueError(
            "Không còn bản ghi nào sau quá trình tiền xử lý."
        )

    # --------------------------------------------------------
    # 5.12. Kiểm tra dữ liệu sạch
    # --------------------------------------------------------

    if df["InvoiceNo"].isna().any():
        raise ValueError("InvoiceNo vẫn còn thiếu.")

    if df["StockCode"].isna().any():
        raise ValueError("StockCode vẫn còn thiếu.")

    if (df["Quantity"] <= 0).any():
        raise ValueError("Quantity vẫn còn không hợp lệ.")

    if (df["UnitPrice"] <= 0).any():
        raise ValueError("UnitPrice vẫn còn không hợp lệ.")

    if df["InvoiceDate"].isna().any():
        raise ValueError("InvoiceDate vẫn còn thiếu.")

    if df.duplicated().any():
        raise ValueError("Dữ liệu vẫn còn bản ghi trùng.")

    # --------------------------------------------------------
    # 5.13. Tạo bộ dữ liệu riêng cho phân tích khách hàng
    # --------------------------------------------------------

    customer_df = df.dropna(
        subset=["CustomerID"]
    ).copy()

    customer_df = customer_df.reset_index(drop=True)

    # --------------------------------------------------------
    # 5.14. Xuất dữ liệu Parquet và CSV
    # --------------------------------------------------------

    # Dữ liệu đầy đủ: RQ1 và RQ3
    df.to_parquet(
        RETAIL_PARQUET,
        index=False,
        engine="pyarrow"
    )

    df.to_csv(
        RETAIL_CSV,
        index=False,
        encoding="utf-8-sig"
    )

    # Dữ liệu có CustomerID: RQ2
    customer_df.to_parquet(
        CUSTOMER_RETAIL_PARQUET,
        index=False,
        engine="pyarrow"
    )

    customer_df.to_csv(
        CUSTOMER_RETAIL_CSV,
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 5.15. Xuất nhật ký tiền xử lý
    # --------------------------------------------------------

    audit_df = pd.DataFrame(audit)

    audit_df.to_csv(
        AUDIT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 5.16. Xuất báo cáo chất lượng dữ liệu
    # --------------------------------------------------------

    quality_full = get_data_quality_summary(
        df,
        "After Cleaning - All Valid Transactions"
    )

    quality_customer = get_data_quality_summary(
        customer_df,
        "After Cleaning - Transactions With CustomerID"
    )

    quality_df = pd.DataFrame([
        quality_before,
        quality_full,
        quality_customer
    ])

    quality_df.to_csv(
        QUALITY_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 5.17. Hiển thị kết quả
    # --------------------------------------------------------

    print("\n========== KẾT QUẢ TIỀN XỬ LÝ ==========")

    print("Số dòng ban đầu:", initial_rows)
    print("Số dòng hợp lệ:", len(df))
    print("Số dòng có CustomerID:", len(customer_df))
    print("Số dòng thiếu CustomerID được giữ lại:", df["CustomerID"].isna().sum())

    print("Tổng doanh thu:", round(df["Revenue"].sum(), 2))
    print("Số khách hàng:", df["CustomerID"].nunique())
    print("Số hóa đơn:", df["InvoiceNo"].nunique())
    print("Số sản phẩm:", df["StockCode"].nunique())

    print("\n========== NHẬT KÝ TIỀN XỬ LÝ ==========")
    print(audit_df.to_string(index=False))

    print("\n========== CHẤT LƯỢNG DỮ LIỆU ==========")
    print(quality_df.to_string(index=False))

    print("\n========== CÁC FILE ĐÃ XUẤT ==========")
    print("Retail Parquet:", RETAIL_PARQUET)
    print("Retail CSV:", RETAIL_CSV)
    print("Customer Retail Parquet:", CUSTOMER_RETAIL_PARQUET)
    print("Customer Retail CSV:", CUSTOMER_RETAIL_CSV)
    print("Audit:", AUDIT_FILE)
    print("Quality:", QUALITY_FILE)

    print("\n========== TIỀN XỬ LÝ HOÀN TẤT ==========")

    return df, customer_df


# ============================================================
# 6. CHẠY CHƯƠNG TRÌNH
# ============================================================

if __name__ == "__main__":

    cleaned_retail, cleaned_customer_retail = preprocess_data()
