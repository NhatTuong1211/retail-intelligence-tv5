"""
Module TV4 - Chiến lược kinh doanh, hồ sơ khách hàng 360° và xuất kế hoạch chiến dịch.

Ba hàm giao tiếp chuẩn (không đổi tên):
    - get_segment_strategy(...)
    - get_customer_360_profile(...)
    - export_campaign_plan(...)

Hàm phụ trợ: normalize_customer_id, build_segment_basket, campaign_plan_to_csv_bytes.
Mọi gợi ý sản phẩm đều gọi recommend_products() của TV3, không tự tạo luật kết hợp.
"""
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from src.recommendation import recommend_products

# Số sản phẩm lấy làm giỏ hàng đại diện của mỗi phân khúc (căn cứ ghi trong strategy_evaluation.csv)
TOP_K_SEGMENT_BASKET = 5
TOP_N_RECOMMENDATIONS = 5

CAMPAIGN_REQUIRED_COLS = [
    "CustomerID",
    "Recency",
    "Frequency",
    "Monetary",
    "SegmentName",
    "PriorityReason",
    "RecommendedAction",
    "CrossSellProducts",
]


def normalize_customer_id(customer_id: Any) -> Optional[str]:
    """Chuẩn hóa CustomerID về chuỗi sạch (bỏ khoảng trắng, bỏ đuôi '.0'); rỗng/NaN trả về None."""
    if customer_id is None:
        return None
    if isinstance(customer_id, float) and pd.isna(customer_id):
        return None
    cleaned = str(customer_id).strip()
    if cleaned.endswith(".0"):
        cleaned = cleaned[:-2]
    if not cleaned or cleaned.lower() in {"nan", "none", "null", "<na>"}:
        return None
    return cleaned


def _catalog_lookup(catalog_df: pd.DataFrame) -> pd.DataFrame:
    """Bảng ánh xạ StockCode -> Description/DisplayLabel (mỗi mã một dòng)."""
    cols = ["StockCode", "Description"]
    if "DisplayLabel" in catalog_df.columns:
        cols.append("DisplayLabel")
    return catalog_df[cols].drop_duplicates(subset=["StockCode"])


def build_segment_basket(
    df_customer: pd.DataFrame,
    cluster_id: int,
    catalog_df: pd.DataFrame,
    top_k: int = TOP_K_SEGMENT_BASKET,
) -> pd.DataFrame:
    """
    Giỏ hàng ĐẠI DIỆN của phân khúc: Top-K sản phẩm xuất hiện trong nhiều hóa đơn nhất
    của các khách hàng thuộc phân khúc. Đây không phải một hóa đơn thực tế.

    Raises
    ------
    ValueError
        Nếu df_customer thiếu cột 'ClusterID'.
    """
    if "ClusterID" not in df_customer.columns:
        raise ValueError(
            "df_customer thiếu cột 'ClusterID'. Hãy gộp customer_segments vào df_customer trước khi gọi hàm."
        )

    cluster_tx = df_customer[df_customer["ClusterID"] == cluster_id]
    if cluster_tx.empty:
        return pd.DataFrame(columns=["StockCode", "Description", "InvoiceCount"])

    top_items = (
        cluster_tx.groupby("StockCode", as_index=False)["InvoiceNo"]
        .nunique()
        .rename(columns={"InvoiceNo": "InvoiceCount"})
        # Sắp xếp phụ theo StockCode để kết quả ổn định giữa các lần chạy khi bằng điểm
        .sort_values(by=["InvoiceCount", "StockCode"], ascending=[False, True])
        .head(top_k)
    )
    return top_items.merge(_catalog_lookup(catalog_df), on="StockCode", how="left").reset_index(drop=True)


def campaign_plan_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Chuyển DataFrame kế hoạch chiến dịch sang bytes CSV mã hóa UTF-8-SIG (dùng cho st.download_button)."""
    return df.to_csv(index=False).encode("utf-8-sig")


def get_segment_strategy(
    cluster_id: int,
    strategy_df: pd.DataFrame,
    profile_df: pd.DataFrame,
    df_customer: pd.DataFrame,
    rules_df: pd.DataFrame,
    catalog_df: pd.DataFrame,
) -> Optional[Dict[str, Any]]:
    """
    Lấy đặc điểm RFM, chiến lược chăm sóc, giỏ hàng đại diện và gợi ý bán kèm của một phân khúc.

    Parameters
    ----------
    cluster_id : int
        Mã cụm kỹ thuật (ClusterID).
    strategy_df : pd.DataFrame
        business_strategy.csv.
    profile_df : pd.DataFrame
        segment_profiles.csv.
    df_customer : pd.DataFrame
        Giao dịch sạch đã gắn cột 'ClusterID'.
    rules_df : pd.DataFrame
        association_rules.csv (của TV3).
    catalog_df : pd.DataFrame
        product_catalog.csv (của TV3).

    Returns
    -------
    Optional[Dict[str, Any]]
        Dict gồm: cluster_id, segment_name, profile, strategy, representative_basket,
        basket_note, recommendations, message. Trả None nếu không tìm thấy cluster_id.

    Invalid Input Handling
    ----------------------
    - df_customer thiếu 'ClusterID': ném ValueError mô tả rõ nguyên nhân.
    - cluster_id không có trong strategy_df hoặc profile_df: trả về None.
    - Không có luật phù hợp: recommendations là DataFrame rỗng kèm message.

    Examples
    --------
    >>> res = get_segment_strategy(0, strategy_df, profile_df, df_with_cluster, rules_df, catalog_df)
    >>> print(res["segment_name"], len(res["recommendations"]))
    """
    if "ClusterID" not in df_customer.columns:
        raise ValueError(
            "df_customer thiếu cột 'ClusterID'. Cần gộp customer_segments trước khi gọi get_segment_strategy()."
        )

    try:
        cluster_key = int(cluster_id)
    except (TypeError, ValueError):
        return None

    strat_rows = strategy_df[strategy_df["ClusterID"] == cluster_key]
    prof_rows = profile_df[profile_df["ClusterID"] == cluster_key]
    if strat_rows.empty or prof_rows.empty:
        return None

    strat_info = strat_rows.iloc[0].to_dict()
    prof_info = prof_rows.iloc[0].to_dict()

    rep_basket_df = build_segment_basket(df_customer, cluster_key, catalog_df, top_k=TOP_K_SEGMENT_BASKET)
    basket_codes = rep_basket_df["StockCode"].dropna().astype(str).tolist()

    rec_df = pd.DataFrame()
    if basket_codes and rules_df is not None and not rules_df.empty:
        rec_df = recommend_products(basket_codes, rules_df, catalog_df, top_n=TOP_N_RECOMMENDATIONS)

    message = ""
    if rec_df is None or rec_df.empty:
        rec_df = pd.DataFrame()
        message = "Không tìm thấy luật kết hợp phù hợp cho giỏ hàng đại diện của phân khúc này."

    return {
        "cluster_id": cluster_key,
        "segment_name": strat_info.get("SegmentName", prof_info.get("SegmentName", "")),
        "profile": prof_info,
        "strategy": strat_info,
        "representative_basket": rep_basket_df,
        "basket_note": (
            f"Giỏ hàng đại diện gồm Top-{TOP_K_SEGMENT_BASKET} sản phẩm xuất hiện trong nhiều hóa đơn nhất "
            "của phân khúc (không phải hóa đơn thực tế)."
        ),
        "recommendations": rec_df,
        "message": message,
    }


def get_customer_360_profile(
    customer_id: Any,
    df_customer: pd.DataFrame,
    segments_df: pd.DataFrame,
    strategy_df: pd.DataFrame,
    rules_df: pd.DataFrame,
    catalog_df: pd.DataFrame,
) -> Optional[Dict[str, Any]]:
    """
    Hồ sơ khách hàng 360° gồm 6 khối: RFM, phân khúc, sản phẩm thường mua, hóa đơn thực tế gần nhất,
    gợi ý cá nhân hóa từ hóa đơn gần nhất và chiến lược chăm sóc.

    Parameters
    ----------
    customer_id : Any
        Mã khách hàng (chuỗi hoặc số).
    df_customer : pd.DataFrame
        cleaned_customer_retail (CustomerID kiểu chuỗi).
    segments_df : pd.DataFrame
        customer_segments.csv.
    strategy_df : pd.DataFrame
        business_strategy.csv.
    rules_df : pd.DataFrame
        association_rules.csv (của TV3).
    catalog_df : pd.DataFrame
        product_catalog.csv (của TV3).

    Returns
    -------
    Optional[Dict[str, Any]]
        Dict gồm customer_id, rfm, segment, frequent_products, latest_invoice,
        personalized_recommendations, recommendation_message, strategy.
        Trả None nếu customer_id rỗng hoặc không tồn tại.

    Invalid Input Handling
    ----------------------
    - customer_id rỗng/None/NaN: không tra cứu, trả None.
    - customer_id không có trong segments_df: trả None.
    - Hóa đơn gần nhất không khớp luật nào: gợi ý là DataFrame rỗng kèm thông báo.

    Examples
    --------
    >>> p = get_customer_360_profile("17850", df_customer, segments_df, strategy_df, rules_df, catalog_df)
    >>> if p: print(p["segment"]["SegmentName"])
    """
    cid = normalize_customer_id(customer_id)
    if cid is None:
        return None

    seg_ids = segments_df["CustomerID"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    matched_seg = segments_df[seg_ids == cid]
    if matched_seg.empty:
        return None

    seg_row = matched_seg.iloc[0]
    cluster_id = int(seg_row["ClusterID"])
    segment_name = str(seg_row["SegmentName"])

    # Lọc giao dịch của khách bằng phép so sánh vectơ (không dùng apply từng dòng để tránh chậm)
    tx_ids = df_customer["CustomerID"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    cust_tx = df_customer[tx_ids == cid].copy()

    cat_clean = _catalog_lookup(catalog_df)

    if cust_tx.empty:
        frequent_df = pd.DataFrame()
        latest_info = {"invoice_no": None, "invoice_date": None, "items": pd.DataFrame()}
        rec_df = pd.DataFrame()
        rec_message = "Khách hàng chưa có dữ liệu giao dịch chi tiết để gợi ý."
    else:
        cust_tx["StockCode"] = cust_tx["StockCode"].astype(str).str.strip()
        cust_tx["InvoiceDate"] = pd.to_datetime(cust_tx["InvoiceDate"])

        # Khối 3: sản phẩm thường mua trong lịch sử (theo số hóa đơn xuất hiện)
        frequent_df = (
            cust_tx.groupby("StockCode", as_index=False)
            .agg(
                InvoiceCount=("InvoiceNo", "nunique"),
                TotalQuantity=("Quantity", "sum"),
                TotalRevenue=("Revenue", "sum"),
            )
            .sort_values(by=["InvoiceCount", "TotalRevenue", "StockCode"], ascending=[False, False, True])
            .head(10)
            .merge(cat_clean, on="StockCode", how="left")
            .reset_index(drop=True)
        )

        # Khối 4: hóa đơn thực tế gần nhất (không gộp toàn bộ lịch sử)
        latest_row = cust_tx.sort_values(by=["InvoiceDate", "InvoiceNo"], ascending=[False, False]).iloc[0]
        latest_inv_no = str(latest_row["InvoiceNo"])
        latest_lines = cust_tx[cust_tx["InvoiceNo"].astype(str) == latest_inv_no]
        # Gộp các dòng trùng StockCode trong cùng hóa đơn
        latest_items_df = (
            latest_lines.groupby("StockCode", as_index=False)
            .agg(Quantity=("Quantity", "sum"), UnitPrice=("UnitPrice", "mean"), Revenue=("Revenue", "sum"))
            .merge(cat_clean, on="StockCode", how="left")
        )
        latest_info = {
            "invoice_no": latest_inv_no,
            "invoice_date": latest_row["InvoiceDate"],
            "items": latest_items_df,
        }

        # Khối 5: gợi ý cá nhân hóa từ giỏ của hóa đơn gần nhất
        latest_codes = latest_items_df["StockCode"].dropna().tolist()
        rec_df = pd.DataFrame()
        if latest_codes and rules_df is not None and not rules_df.empty:
            rec_df = recommend_products(latest_codes, rules_df, catalog_df, top_n=TOP_N_RECOMMENDATIONS)

        if rec_df is None or rec_df.empty:
            rec_df = pd.DataFrame()
            rec_message = "Không tìm thấy luật kết hợp phù hợp với giỏ hàng của hóa đơn gần nhất."
        else:
            rec_message = ""

    # Khối 6: chiến lược chăm sóc theo cụm
    strat_match = strategy_df[strategy_df["ClusterID"] == cluster_id]
    strat_dict = strat_match.iloc[0].to_dict() if not strat_match.empty else {}

    return {
        "customer_id": cid,
        "rfm": {
            "Recency": int(seg_row["Recency"]),
            "Frequency": int(seg_row["Frequency"]),
            "Monetary": float(seg_row["Monetary"]),
        },
        "segment": {"ClusterID": cluster_id, "SegmentName": segment_name},
        "frequent_products": frequent_df,
        "latest_invoice": latest_info,
        "personalized_recommendations": rec_df,
        "recommendation_message": rec_message,
        "strategy": strat_dict,
    }


def export_campaign_plan(
    priority_df: pd.DataFrame,
    segment_filter: Optional[Union[str, List[str]]] = None,
) -> pd.DataFrame:
    """
    Chuẩn hóa và lọc danh sách khách hàng ưu tiên theo phân khúc để xuất kế hoạch chiến dịch.

    Parameters
    ----------
    priority_df : pd.DataFrame
        priority_customers.csv.
    segment_filter : Optional[Union[str, List[str]]], default=None
        Tên phân khúc hoặc danh sách tên. None, "" hoặc "Tất cả" nghĩa là giữ toàn bộ.

    Returns
    -------
    pd.DataFrame
        Bảng đã lọc: các cột bắt buộc đứng trước, các cột bổ sung (nếu có) đứng sau.
        Lọc ra rỗng thì trả DataFrame rỗng đúng cấu trúc cột.

    Invalid Input Handling
    ----------------------
    - priority_df không phải DataFrame: ném TypeError.
    - Thiếu cột bắt buộc: ném ValueError liệt kê tên cột thiếu.

    Examples
    --------
    >>> plan = export_campaign_plan(priority_df, "Khách hàng giá trị cao")
    >>> data = campaign_plan_to_csv_bytes(plan)
    """
    if not isinstance(priority_df, pd.DataFrame):
        raise TypeError("priority_df phải là pandas DataFrame.")

    missing_cols = [c for c in CAMPAIGN_REQUIRED_COLS if c not in priority_df.columns]
    if missing_cols:
        raise ValueError(f"priority_df thiếu các cột bắt buộc sau: {missing_cols}")

    df_out = priority_df.copy()
    df_out["CustomerID"] = df_out["CustomerID"].apply(normalize_customer_id)

    if isinstance(segment_filter, str):
        if segment_filter.strip() and segment_filter != "Tất cả":
            df_out = df_out[df_out["SegmentName"] == segment_filter]
    elif isinstance(segment_filter, (list, tuple, set)):
        chosen = [s for s in segment_filter if s]
        if chosen and "Tất cả" not in chosen:
            df_out = df_out[df_out["SegmentName"].isin(chosen)]

    extra_cols = [c for c in df_out.columns if c not in CAMPAIGN_REQUIRED_COLS]
    return df_out[CAMPAIGN_REQUIRED_COLS + extra_cols].reset_index(drop=True)
