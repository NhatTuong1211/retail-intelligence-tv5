
"""
analytics.py
------------
Các hàm xử lý và tổng hợp dữ liệu phục vụ Dashboard:
Trang 1 - Tổng quan doanh thu.

Nguồn dữ liệu:
data/processed/cleaned_retail.parquet
"""

from pathlib import Path

import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

try:
    from src.config import PROCESSED_DIR
except ImportError:
    from config import PROCESSED_DIR


RETAIL_DATA_PATH = Path(PROCESSED_DIR) / "cleaned_retail.parquet"


# ============================================================
# 2. LOAD DATA
# ============================================================

def load_retail_data():
    """
    Đọc dữ liệu bán lẻ đã làm sạch từ file Parquet.

    Giữ lại các giao dịch thiếu CustomerID vì đây vẫn là
    những giao dịch hợp lệ khi phân tích doanh thu.
    """

    if not RETAIL_DATA_PATH.exists():
        raise FileNotFoundError(
            f"Không tìm thấy dữ liệu: {RETAIL_DATA_PATH}"
        )

    df = pd.read_parquet(RETAIL_DATA_PATH)

    required_columns = [
        "InvoiceNo",
        "StockCode",
        "Description",
        "Quantity",
        "InvoiceDate",
        "UnitPrice",
        "CustomerID",
        "Country",
        "Revenue",
    ]

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Dữ liệu thiếu các cột: {missing_columns}"
        )

    # Chuẩn hóa kiểu dữ liệu
    df["InvoiceNo"] = df["InvoiceNo"].astype("string")
    df["StockCode"] = df["StockCode"].astype("string")
    df["CustomerID"] = df["CustomerID"].astype("string")

    df["InvoiceDate"] = pd.to_datetime(
        df["InvoiceDate"], errors="coerce"
    )

    df["Quantity"] = pd.to_numeric(
        df["Quantity"], errors="coerce"
    )

    df["UnitPrice"] = pd.to_numeric(
        df["UnitPrice"], errors="coerce"
    )

    df["Revenue"] = pd.to_numeric(
        df["Revenue"], errors="coerce"
    )

    return df


# ============================================================
# 3. FILTER DATA
# ============================================================

def filter_retail_data(
    df,
    start_date=None,
    end_date=None,
    countries=None,
    products=None,
):
    """
    Lọc dữ liệu theo:
    - Khoảng thời gian
    - Quốc gia
    - Sản phẩm

    end_date được tính bao gồm cả ngày được chọn.
    """

    filtered = df.copy()

    filtered["InvoiceDate"] = pd.to_datetime(
        filtered["InvoiceDate"], errors="coerce"
    )

    if start_date is not None:
        start_date = pd.Timestamp(start_date)
        filtered = filtered[
            filtered["InvoiceDate"] >= start_date
        ]

    if end_date is not None:
        end_date = pd.Timestamp(end_date)
        end_exclusive = end_date + pd.Timedelta(days=1)

        filtered = filtered[
            filtered["InvoiceDate"] < end_exclusive
        ]

    if countries:
        filtered = filtered[
            filtered["Country"].isin(countries)
        ]

    if products:
        filtered = filtered[
            filtered["StockCode"].isin(
                [str(product) for product in products]
            )
        ]

    return filtered.copy()


# ============================================================
# 4. OVERVIEW KPI
# ============================================================

def get_overview(df):
    """
    Tính các chỉ số tổng quan:
    - Tổng doanh thu
    - Số hóa đơn
    - Số khách hàng có mã
    - Số sản phẩm
    """

    if df.empty:
        return {
            "total_revenue": 0,
            "total_invoices": 0,
            "total_customers": 0,
            "total_products": 0,
        }

    return {
        "total_revenue": float(df["Revenue"].sum()),
        "total_invoices": int(df["InvoiceNo"].nunique()),
        "total_customers": int(df["CustomerID"].dropna().nunique()),
        "total_products": int(df["StockCode"].nunique()),
    }


def get_dashboard_kpis(df):
    """Hàm tương thích với Dashboard Trang 1."""

    return get_overview(df)


# ============================================================
# 5. REVENUE BY MONTH
# ============================================================

def revenue_by_month(df):
    """Tổng hợp doanh thu theo tháng."""

    if df.empty:
        return pd.DataFrame(
            columns=["Month", "Revenue", "InvoiceCount", "CustomerCount"]
        )

    data = df.copy()
    data["InvoiceDate"] = pd.to_datetime(data["InvoiceDate"])

    data["Month"] = (
        data["InvoiceDate"].dt.to_period("M").astype(str)
    )

    result = (
        data.groupby("Month", as_index=False)
        .agg(
            Revenue=("Revenue", "sum"),
            InvoiceCount=("InvoiceNo", "nunique"),
            CustomerCount=("CustomerID", "nunique"),
        )
        .sort_values("Month")
        .reset_index(drop=True)
    )

    return result


def get_monthly_revenue(df):
    return revenue_by_month(df)


# ============================================================
# 6. REVENUE BY WEEKDAY
# ============================================================

def revenue_by_weekday(df):
    """Tổng hợp doanh thu theo ngày trong tuần."""

    weekdays = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]

    if df.empty:
        return pd.DataFrame(
            columns=["Weekday", "Revenue", "InvoiceCount", "CustomerCount"]
        )

    data = df.copy()
    data["InvoiceDate"] = pd.to_datetime(data["InvoiceDate"])

    data["WeekdayNumber"] = data["InvoiceDate"].dt.dayofweek
    data["Weekday"] = data["WeekdayNumber"].map(
        dict(enumerate(weekdays))
    )

    result = (
        data.groupby(
            ["WeekdayNumber", "Weekday"],
            as_index=False
        )
        .agg(
            Revenue=("Revenue", "sum"),
            InvoiceCount=("InvoiceNo", "nunique"),
            CustomerCount=("CustomerID", "nunique"),
        )
        .sort_values("WeekdayNumber")
        .reset_index(drop=True)
    )

    return result


def get_weekday_revenue(df):
    return revenue_by_weekday(df)


# ============================================================
# 7. REVENUE BY HOUR
# ============================================================

def revenue_by_hour(df):
    """Tổng hợp doanh thu theo giờ trong ngày."""

    if df.empty:
        return pd.DataFrame(
            columns=["Hour", "Revenue", "InvoiceCount", "CustomerCount"]
        )

    data = df.copy()
    data["InvoiceDate"] = pd.to_datetime(data["InvoiceDate"])

    data["Hour"] = data["InvoiceDate"].dt.hour

    result = (
        data.groupby("Hour", as_index=False)
        .agg(
            Revenue=("Revenue", "sum"),
            InvoiceCount=("InvoiceNo", "nunique"),
            CustomerCount=("CustomerID", "nunique"),
        )
    )

    # Bổ sung đầy đủ 24 giờ
    result = (
        result.set_index("Hour")
        .reindex(range(24), fill_value=0)
        .rename_axis("Hour")
        .reset_index()
    )

    return result


def get_hourly_revenue(df):
    return revenue_by_hour(df)


# ============================================================
# 8. REVENUE BY COUNTRY
# ============================================================

def revenue_by_country(df):
    """Tổng hợp doanh thu theo quốc gia."""

    columns = [
        "Country",
        "Revenue",
        "InvoiceCount",
        "CustomerCount",
        "Quantity",
        "RevenueShare",
    ]

    if df.empty:
        return pd.DataFrame(columns=columns)

    result = (
        df.groupby("Country", as_index=False)
        .agg(
            Revenue=("Revenue", "sum"),
            InvoiceCount=("InvoiceNo", "nunique"),
            CustomerCount=("CustomerID", "nunique"),
            Quantity=("Quantity", "sum"),
        )
        .sort_values("Revenue", ascending=False)
        .reset_index(drop=True)
    )

    total_revenue = result["Revenue"].sum()

    if total_revenue != 0:
        result["RevenueShare"] = (
            result["Revenue"] / total_revenue * 100
        )
    else:
        result["RevenueShare"] = 0.0

    return result


def get_country_revenue(df):
    return revenue_by_country(df)


# ============================================================
# 9. PRODUCT REVENUE
# ============================================================

def _product_summary(df):
    """
    Tổng hợp doanh thu theo StockCode.

    Mỗi StockCode chỉ xuất hiện một lần.
    Description được lấy làm tên đại diện.
    """

    columns = [
        "StockCode",
        "Description",
        "Revenue",
        "RevenueShare",
        "Quantity",
        "InvoiceCount",
        "CustomerCount",
    ]

    if df.empty:
        return pd.DataFrame(columns=columns)

    data = df.copy()

    # Tổng hợp theo mã sản phẩm
    summary = (
        data.groupby("StockCode", as_index=False)
        .agg(
            Revenue=("Revenue", "sum"),
            Quantity=("Quantity", "sum"),
            InvoiceCount=("InvoiceNo", "nunique"),
            CustomerCount=("CustomerID", "nunique"),
        )
    )

    # Lấy mô tả đại diện cho mỗi StockCode
    descriptions = (
        data.dropna(subset=["Description"])
        .groupby("StockCode")["Description"]
        .first()
        .reset_index()
    )

    summary = summary.merge(
        descriptions,
        on="StockCode",
        how="left",
    )

    total_revenue = summary["Revenue"].sum()

    if total_revenue != 0:
        summary["RevenueShare"] = (
            summary["Revenue"] / total_revenue * 100
        )
    else:
        summary["RevenueShare"] = 0.0

    summary = summary[columns]

    return (
        summary.sort_values("Revenue", ascending=False)
        .reset_index(drop=True)
    )


def top_products(df, top_n=10):
    """Lấy Top N sản phẩm có doanh thu cao nhất."""

    summary = _product_summary(df)

    return summary.head(top_n).reset_index(drop=True)


def get_product_revenue(df):
    return top_products(df, top_n=10)


# ============================================================
# 10. PRODUCT PARETO ANALYSIS
# ============================================================

def product_pareto(df):
    """
    Phân tích Pareto theo doanh thu sản phẩm.

    Kết quả gồm:
    - Revenue: doanh thu sản phẩm
    - RevenueShare: tỷ trọng doanh thu (%)
    - CumulativeRevenueShare: tỷ trọng doanh thu tích lũy (%)
    """

    result = _product_summary(df)

    if result.empty:
        result["CumulativeRevenueShare"] = pd.Series(
            dtype="float64"
        )
        return result

    result = result.sort_values(
        "Revenue",
        ascending=False
    ).reset_index(drop=True)

    total_revenue = result["Revenue"].sum()

    if total_revenue > 0:
        result["RevenueShare"] = (
            result["Revenue"] / total_revenue * 100
        )

        result["CumulativeRevenueShare"] = (
            result["RevenueShare"].cumsum()
        )
    else:
        result["RevenueShare"] = 0.0
        result["CumulativeRevenueShare"] = 0.0

    return result


def get_product_pareto(df):
    """
    Trả về:
    - pareto_df: dữ liệu Pareto
    - summary: thông tin mức độ tập trung doanh thu
    """

    pareto_df = product_pareto(df)

    if pareto_df.empty:
        summary = {
            "total_products": 0,
            "products_for_80_percent": 0,
            "products_percentage": 0.0,
        }

        return pareto_df, summary

    total_products = len(pareto_df)

    target = pareto_df[
        pareto_df["CumulativeRevenueShare"] >= 80
    ]

    if target.empty:
        products_for_80 = total_products
    else:
        products_for_80 = int(target.index[0]) + 1

    summary = {
        "total_products": total_products,
        "products_for_80_percent": products_for_80,
        "products_percentage": (
            products_for_80 / total_products * 100
        ),
    }

    return pareto_df, summary
