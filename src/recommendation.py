"""
src/recommendation.py
Module khai phá luật kết hợp, xây dựng Baseline bán chạy nhất, gợi ý sản phẩm
và đánh giá Hit Rate@N cho hệ thống Retail Intelligence System (TV3 - RQ3 & Tính năng B).
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth
from mlxtend.preprocessing import TransactionEncoder

logger = logging.getLogger(__name__)

# Nạp đường dẫn chuẩn từ src/config.py (do TV5 quản lý) kèm fallback tương đối an toàn
try:
    import src.config as _cfg

    PROJECT_ROOT = Path(getattr(_cfg, "PROJECT_ROOT", Path(__file__).resolve().parents[1]))
    PROCESSED_DIR = Path(
        getattr(
            _cfg,
            "PROCESSED_DIR",
            getattr(_cfg, "DATA_PROCESSED_DIR", getattr(_cfg, "PROCESSED_DATA_DIR", PROJECT_ROOT / "data" / "processed")),
        )
    )
    MODELS_DIR = Path(getattr(_cfg, "MODELS_DIR", getattr(_cfg, "MODEL_DIR", PROJECT_ROOT / "models")))
except ImportError:
    PROJECT_ROOT = Path(__file__).resolve().parents[1]
    PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
    MODELS_DIR = PROJECT_ROOT / "models"

DEFAULT_RETAIL_PARQUET = PROCESSED_DIR / "cleaned_retail.parquet"
DEFAULT_CATALOG_CSV = PROCESSED_DIR / "product_catalog.csv"
DEFAULT_TRAIN_BASKETS_CSV = PROCESSED_DIR / "train_baskets.csv"
DEFAULT_VAL_BASKETS_CSV = PROCESSED_DIR / "validation_baskets.csv"
DEFAULT_TEST_BASKETS_CSV = PROCESSED_DIR / "test_baskets.csv"
DEFAULT_ITEMSETS_CSV = PROCESSED_DIR / "frequent_itemsets.csv"
DEFAULT_RULES_CSV = PROCESSED_DIR / "association_rules.csv"
DEFAULT_POPULAR_CSV = PROCESSED_DIR / "popular_items.csv"
DEFAULT_EVAL_CSV = PROCESSED_DIR / "recommendation_evaluation.csv"
DEFAULT_META_JSON = MODELS_DIR / "association_rules_meta.json"

RANDOM_STATE = 42
CANONICAL_OBSERVED_COL = "ObservedBasket"
FALLBACK_RANKING_STRATEGY = "composite"

# Danh sách mã StockCode phi hàng hóa trong UCI Online Retail (khớp chính xác trên StockCode)
NON_PRODUCT_EXACT_CODES = {
    "POST",          # Postage
    "DOT",           # Dotcom Postage
    "M",             # Manual
    "D",             # Discount
    "S",             # Samples
    "C2",            # Carriage
    "B",             # Adjust bad debt
    "CRUK",          # CRUK Commission
    "BANK CHARGES",  # Bank Charges
    "AMAZONFEE",     # Amazon Fee
    "PADS",          # Pads to match all cushions
    "ADJUST",        # Adjustment by john on 26/01/2010
    "ADJUST2",       # Adjustment by Peter on 24/05/2010
}
NON_PRODUCT_CODE_PREFIXES = ("GIFT_0001_",)  # Dotcomgiftshop gift vouchers

# Bộ nhớ đệm luật đã biên dịch theo mã băm nội dung SHA-256
_COMPILED_RULES_CACHE: Dict[str, List[Dict[str, Any]]] = {}


def _is_missing_token(series: pd.Series) -> pd.Series:
    """Xác định phần tử bị thiếu (NaN/None) hoặc chuỗi rỗng/'nan'/'none'/'null'."""
    s = series.fillna("").astype(str).str.strip()
    return series.isna() | (s == "") | (s.str.lower().isin({"nan", "none", "null"}))


def is_non_product_code(stock_code: Any) -> bool:
    """Xác định mã StockCode phi hàng hóa (phí vận chuyển, điều chỉnh, chiết khấu, voucher...)."""
    if stock_code is None or (isinstance(stock_code, float) and np.isnan(stock_code)):
        return True
    code_up = str(stock_code).strip().upper()
    if not code_up or code_up in {"NAN", "NONE", "NULL"}:
        return True
    if code_up in NON_PRODUCT_EXACT_CODES:
        return True
    return any(code_up.startswith(prefix) for prefix in NON_PRODUCT_CODE_PREFIXES)


def _non_product_mask(stock_code_series: pd.Series) -> pd.Series:
    """Trả về Series boolean đánh dấu các dòng có StockCode phi hàng hóa."""
    s_up = stock_code_series.fillna("").astype(str).str.strip().str.upper()
    mask = s_up.isin(NON_PRODUCT_EXACT_CODES)
    for prefix in NON_PRODUCT_CODE_PREFIXES:
        mask = mask | s_up.str.startswith(prefix)
    return mask


def _parse_json_list(value: Any) -> List[str]:
    """Chuyển đổi chuỗi JSON array (hoặc list/set) sang list[str] chuẩn hóa."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return [
            str(x).strip()
            for x in value
            if x is not None and str(x).strip() and str(x).strip().lower() not in {"nan", "none", "null"}
        ]
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return []
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [
                    str(x).strip()
                    for x in parsed
                    if x is not None and str(x).strip() and str(x).strip().lower() not in {"nan", "none", "null"}
                ]
        except json.JSONDecodeError:
            return [
                x.strip()
                for x in s.split(",")
                if x.strip() and x.strip().lower() not in {"nan", "none", "null"}
            ]
    return []


def _to_json_array(items: Sequence[Any]) -> str:
    """Tuần tự hóa danh sách mã sản phẩm thành chuỗi JSON array chuẩn."""
    clean_items = [
        str(x).strip()
        for x in items
        if x is not None and str(x).strip() and str(x).strip().lower() not in {"nan", "none", "null"}
    ]
    return json.dumps(clean_items, ensure_ascii=False)


def _deterministic_invoice_seed(invoice_no: str, base_seed: int = RANDOM_STATE) -> int:
    """
    Tạo hạt giống ngẫu nhiên tái lập theo từng InvoiceNo từ `base_seed = 42`
    thông qua hàm băm SHA-256(f"{base_seed}:{InvoiceNo}").
    Đảm bảo kết quả cố định với random_state=42 và không bị lệch khi đổi thứ tự hóa đơn.
    """
    payload = f"{base_seed}:{str(invoice_no).strip()}".encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], byteorder="big", signed=False)


def _compute_rules_content_hash(rules_df: pd.DataFrame) -> str:
    """Tính mã băm SHA-256 dựa trên nội dung bảng luật để làm khóa cache an toàn."""
    cols = ["antecedents", "consequents", "support", "confidence", "lift"]
    hasher = hashlib.sha256()
    hasher.update(f"shape={rules_df.shape}".encode("utf-8"))
    row_hashes = pd.util.hash_pandas_object(rules_df[cols], index=False).values
    hasher.update(row_hashes.tobytes())
    return hasher.hexdigest()


def _resolve_default_ranking_strategy(meta_path: Path = DEFAULT_META_JSON) -> str:
    """Đọc chiến lược xếp hạng đã chốt từ metadata nếu tồn tại, ngược lại dùng 'composite'."""
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            strat = meta.get("selected_hyperparameters", {}).get("ranking_strategy")
            if strat in {"confidence_lift", "lift_confidence", "composite"}:
                return str(strat)
        except Exception:
            pass
    return FALLBACK_RANKING_STRATEGY


# ==============================================================================
# MỤC 1 & 1.1: KIỂM TRA DỮ LIỆU, CHUẨN HÓA MÃ HOA/THƯỜNG & DANH MỤC SẢN PHẨM
# ==============================================================================

def analyze_and_normalize_stockcodes(
    df_retail: pd.DataFrame,
    case_policy: str = "merge_matching_description",
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Kiểm tra và chuẩn hóa các nhóm StockCode chỉ khác chữ hoa/viết thường."""
    if case_policy not in {"merge_matching_description", "upper", "keep_separate"}:
        raise ValueError(f"case_policy không hợp lệ: {case_policy}")

    df = df_retail.copy()
    valid_mask = ~_is_missing_token(df["StockCode"])
    df.loc[valid_mask, "StockCode"] = df.loc[valid_mask, "StockCode"].astype(str).str.strip()

    valid_codes = df.loc[valid_mask, "StockCode"].unique()
    upper_groups = pd.Series(valid_codes).groupby(pd.Series(valid_codes).str.upper()).apply(list)
    variant_groups = upper_groups[upper_groups.apply(len) > 1].to_dict()

    code_mapping: Dict[str, str] = {}
    merged_groups: Dict[str, List[str]] = {}
    kept_separate_groups: Dict[str, List[str]] = {}

    if case_policy == "keep_separate":
        kept_separate_groups = variant_groups
    elif case_policy == "upper":
        for up_code, variants in variant_groups.items():
            for v in variants:
                code_mapping[v] = up_code
            merged_groups[up_code] = variants
    else:
        has_desc = "Description" in df.columns
        desc_by_code: Dict[str, set] = {}
        if has_desc:
            sub = df.loc[valid_mask & (~_is_missing_token(df["Description"]))].copy()
            sub["desc_norm"] = sub["Description"].astype(str).str.strip().str.upper()
            for code, grp in sub.groupby("StockCode"):
                desc_by_code[code] = set(grp["desc_norm"].unique())

        for up_code, variants in variant_groups.items():
            non_empty_desc_sets = [desc_by_code[v] for v in variants if v in desc_by_code and desc_by_code[v]]
            should_merge = False
            if len(non_empty_desc_sets) <= 1:
                should_merge = True
            else:
                common_descs = set.intersection(*non_empty_desc_sets)
                if len(common_descs) > 0:
                    should_merge = True

            if should_merge:
                for v in variants:
                    code_mapping[v] = up_code
                merged_groups[up_code] = variants
            else:
                kept_separate_groups[up_code] = variants

    if code_mapping:
        df.loc[valid_mask, "StockCode"] = df.loc[valid_mask, "StockCode"].replace(code_mapping)

    report = {
        "case_policy": case_policy,
        "case_variant_groups_total": int(len(variant_groups)),
        "case_variant_groups_merged": int(len(merged_groups)),
        "case_variant_groups_kept_separate": int(len(kept_separate_groups)),
        "merged_examples": dict(list(merged_groups.items())[:10]),
        "kept_separate_examples": dict(list(kept_separate_groups.items())[:10]),
        "case_policy_rationale": (
            "Áp dụng chính sách 'merge_matching_description': gộp các biến thể chữ hoa/thường về chữ hoa "
            "khi chúng có cùng Description chuẩn hóa (hoặc một biến thể thiếu mô tả) để tránh chia đôi Support "
            "và tránh tính nhầm Miss; giữ riêng nếu mô tả thực sự khác nhau."
        ),
    }
    return df, report


def inspect_retail_data_quality(
    df_retail: pd.DataFrame,
    case_policy: str = "merge_matching_description",
    remove_non_product_codes: bool = True,
) -> Dict[str, Any]:
    """Kiểm tra chất lượng tệp cleaned_retail.parquet theo 5 nhóm tiêu chí chuẩn."""
    required_cols = {"InvoiceNo", "StockCode", "Description", "InvoiceDate"}
    missing_cols = required_cols - set(df_retail.columns)
    if missing_cols:
        raise ValueError(f"Thiếu các cột bắt buộc trong dữ liệu giao dịch: {sorted(missing_cols)}")

    df = df_retail.copy()
    missing_inv_mask = _is_missing_token(df["InvoiceNo"])
    missing_stock_mask = _is_missing_token(df["StockCode"])
    valid_row_mask = ~(missing_inv_mask | missing_stock_mask)

    df_valid = df.loc[valid_row_mask].copy()
    df_valid["InvoiceNo"] = df_valid["InvoiceNo"].astype(str).str.strip()
    df_valid["StockCode"] = df_valid["StockCode"].astype(str).str.strip()
    df_valid["InvoiceDate"] = pd.to_datetime(df_valid["InvoiceDate"])

    unique_codes_before = df_valid["StockCode"].unique()
    df_norm, case_report = analyze_and_normalize_stockcodes(df_valid, case_policy=case_policy)

    non_prod_mask = _non_product_mask(df_norm["StockCode"])
    non_prod_codes_found = sorted(df_norm.loc[non_prod_mask, "StockCode"].unique().tolist())
    non_prod_rows_count = int(non_prod_mask.sum())

    df_clean = df_norm.loc[~non_prod_mask].copy() if remove_non_product_codes else df_norm.copy()
    unique_codes_after = df_clean["StockCode"].unique()

    null_desc_mask = _is_missing_token(df_clean["Description"])
    valid_desc = df_clean.loc[~null_desc_mask].copy()
    valid_desc["Description_clean"] = valid_desc["Description"].astype(str).str.strip()
    desc_per_code = valid_desc.groupby("StockCode")["Description_clean"].nunique()
    multi_desc_codes = desc_per_code[desc_per_code > 1]
    codes_without_desc = sorted(set(unique_codes_after) - set(valid_desc["StockCode"].unique()))

    dup_in_invoice_rows = int(df_clean.duplicated(subset=["InvoiceNo", "StockCode"]).sum())
    inv_summary = df_clean.groupby("InvoiceNo").agg(
        n_unique_items=("StockCode", "nunique"),
        invoice_date=("InvoiceDate", "min"),
    )
    single_item_invoices = int((inv_summary["n_unique_items"] == 1).sum())
    eligible_invoices = int((inv_summary["n_unique_items"] >= 2).sum())

    inv_summary["YearMonth"] = inv_summary["invoice_date"].dt.to_period("M").astype(str)
    monthly_df = (
        inv_summary.groupby("YearMonth")
        .agg(
            total_invoices=("n_unique_items", "count"),
            eligible_invoices_ge2=("n_unique_items", lambda s: int((s >= 2).sum())),
            single_item_invoices=("n_unique_items", lambda s: int((s == 1).sum())),
            min_date=("invoice_date", "min"),
            max_date=("invoice_date", "max"),
        )
        .reset_index()
    )
    total_inv_all = max(int(monthly_df["total_invoices"].sum()), 1)
    monthly_df["pct_total_invoices"] = (monthly_df["total_invoices"] / total_inv_all * 100).round(2)
    monthly_df["cum_pct_invoices"] = monthly_df["pct_total_invoices"].cumsum().round(2)

    return {
        "total_rows": int(len(df)),
        "missing_invoice_rows": int(missing_inv_mask.sum()),
        "missing_stockcode_rows": int(missing_stock_mask.sum()),
        "non_product_codes_found": non_prod_codes_found,
        "non_product_rows_removed": non_prod_rows_count if remove_non_product_codes else 0,
        "total_invoices": int(len(inv_summary)),
        "unique_stockcodes_before_norm": int(len(unique_codes_before)),
        "unique_stockcodes_after_norm": int(len(unique_codes_after)),
        "case_variant_report": case_report,
        "null_or_empty_description_rows": int(null_desc_mask.sum()),
        "stockcodes_without_valid_description": codes_without_desc,
        "stockcodes_with_multiple_descriptions": int(len(multi_desc_codes)),
        "duplicate_stockcode_rows_in_invoice": dup_in_invoice_rows,
        "single_item_invoices": single_item_invoices,
        "eligible_invoices_ge2": eligible_invoices,
        "monthly_invoice_stats": monthly_df,
    }


def build_product_catalog(
    df_retail: pd.DataFrame,
    case_policy: str = "merge_matching_description",
    remove_non_product_codes: bool = True,
) -> pd.DataFrame:
    """
    Xây dựng danh mục sản phẩm chuẩn hóa ánh xạ duy nhất mỗi `StockCode` với một `Description`
    đại diện và nhãn hiển thị `DisplayLabel` (`"{StockCode} - {Description}"`) phục vụ giao diện
    tìm kiếm và hiển thị kết quả gợi ý.

    Quy tắc chuẩn hóa:
    1. Loại bỏ an toàn các dòng thiếu `StockCode` (`NaN`, `None`, chuỗi rỗng).
    2. Chuẩn hóa biến thể chữ hoa/thường theo `case_policy` (mặc định gộp về chữ hoa khi cùng
       mô tả sản phẩm, nhưng không bao giờ gộp hai mã khác nhau chỉ vì trùng tên).
    3. Loại bỏ các mã dịch vụ/phi hàng hóa (`POST`, `DOT`, `M`, `D`, `S`, `C2`, `B`, `CRUK`,
       `BANK CHARGES`, `AMAZONFEE`, `PADS`, `ADJUST`, `ADJUST2`, `gift_0001_*`) nếu bật cờ lọc.
    4. Với mỗi `StockCode` có nhiều `Description`, chọn `Description` hợp lệ xuất hiện nhiều nhất
       (`mode`); nếu thiếu hoàn toàn `Description`, dùng chính `StockCode` làm `Description`.

    Parameters
    ----------
    df_retail : pd.DataFrame
        Bảng dữ liệu giao dịch sạch từ TV1, bắt buộc có cột `'StockCode'` và `'Description'`.
    case_policy : {'merge_matching_description', 'upper', 'keep_separate'}, default='merge_matching_description'
        Chính sách chuẩn hóa chữ hoa/thường cho `StockCode`.
    remove_non_product_codes : bool, default=True
        Nếu `True`, loại bỏ các mã phi hàng hóa khỏi danh mục sản phẩm.

    Returns
    -------
    pd.DataFrame
        Bảng danh mục sản phẩm gồm đúng 3 cột `['StockCode', 'Description', 'DisplayLabel']`,
        sắp xếp tăng dần theo `StockCode` và không trùng lặp `StockCode`.

    Raises
    ------
    ValueError
        - Nếu `df_retail` là `None` hoặc rỗng (`df_retail.empty`).
        - Nếu `df_retail` không phải `pd.DataFrame` hoặc thiếu cột `'StockCode'`, `'Description'`.
        - Nếu `case_policy` không thuộc tập giá trị hợp lệ.

    Examples
    --------
    >>> import pandas as pd
    >>> df_sample = pd.DataFrame([
    ...     {"StockCode": "85123A", "Description": "WHITE HANGING HEART T-LIGHT HOLDER"},
    ...     {"StockCode": "85123a", "Description": "WHITE HANGING HEART T-LIGHT HOLDER"},
    ...     {"StockCode": "22423",  "Description": "REGENCY CAKESTAND 3 TIER"},
    ... ])
    >>> catalog = build_product_catalog(df_sample)
    >>> list(catalog.columns)
    ['StockCode', 'Description', 'DisplayLabel']
    >>> catalog.loc[catalog["StockCode"] == "85123A", "DisplayLabel"].iloc[0]
    '85123A - WHITE HANGING HEART T-LIGHT HOLDER'
    """
    if not isinstance(df_retail, pd.DataFrame) or df_retail.empty:
        raise ValueError("Dữ liệu đầu vào df_retail phải là DataFrame không rỗng.")

    required_cols = {"StockCode", "Description"}
    missing = required_cols - set(df_retail.columns)
    if missing:
        raise ValueError(f"df_retail thiếu các cột bắt buộc: {sorted(missing)}")

    df = df_retail[["StockCode", "Description"]].copy()
    valid_code_mask = ~_is_missing_token(df["StockCode"])
    df = df.loc[valid_code_mask].copy()
    if df.empty:
        return pd.DataFrame(columns=["StockCode", "Description", "DisplayLabel"])

    df, _ = analyze_and_normalize_stockcodes(df, case_policy=case_policy)
    df["StockCode"] = df["StockCode"].astype(str).str.strip()

    if remove_non_product_codes:
        df = df.loc[~_non_product_mask(df["StockCode"])].copy()
        if df.empty:
            return pd.DataFrame(columns=["StockCode", "Description", "DisplayLabel"])

    valid_desc_mask = ~_is_missing_token(df["Description"])
    valid_desc = df.loc[valid_desc_mask].copy()
    valid_desc["Description_clean"] = valid_desc["Description"].astype(str).str.strip()

    all_codes = pd.DataFrame({"StockCode": sorted(df["StockCode"].unique())})

    if valid_desc.empty:
        catalog = all_codes.copy()
        catalog["Description"] = catalog["StockCode"]
    else:
        freq = (
            valid_desc.groupby(["StockCode", "Description_clean"])
            .size()
            .reset_index(name="freq")
        )
        freq["desc_len"] = freq["Description_clean"].str.len()
        freq = freq.sort_values(
            by=["StockCode", "freq", "desc_len", "Description_clean"],
            ascending=[True, False, False, True],
        )
        rep = freq.drop_duplicates(subset=["StockCode"], keep="first")[
            ["StockCode", "Description_clean"]
        ].rename(columns={"Description_clean": "Description"})

        catalog = all_codes.merge(rep, on="StockCode", how="left")
        catalog["Description"] = catalog["Description"].fillna(catalog["StockCode"])

    catalog["DisplayLabel"] = catalog["StockCode"] + " - " + catalog["Description"]
    return catalog[["StockCode", "Description", "DisplayLabel"]].reset_index(drop=True)


# ==============================================================================
# MỤC 2 & 2.1: TẠO GIỎ HÀNG THEO HÓA ĐƠN & CHIA DỮ LIỆU THEO THỜI GIAN
# ==============================================================================

def create_invoice_baskets(
    df_retail: pd.DataFrame,
    case_policy: str = "merge_matching_description",
    remove_non_product_codes: bool = True,
) -> pd.DataFrame:
    """Chuyển dữ liệu giao dịch thành giỏ hàng theo InvoiceNo (mỗi hóa đơn là tập StockCode duy nhất)."""
    required_cols = {"InvoiceNo", "StockCode", "InvoiceDate"}
    missing = required_cols - set(df_retail.columns)
    if missing:
        raise ValueError(f"Thiếu cột bắt buộc để tạo giỏ hàng: {sorted(missing)}")

    df = df_retail.copy()
    valid_mask = ~(_is_missing_token(df["InvoiceNo"]) | _is_missing_token(df["StockCode"]))
    df = df.loc[valid_mask].copy()
    df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
    df, _ = analyze_and_normalize_stockcodes(df, case_policy=case_policy)
    df["StockCode"] = df["StockCode"].astype(str).str.strip()

    if remove_non_product_codes:
        df = df.loc[~_non_product_mask(df["StockCode"])].copy()

    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])

    agg_dict: Dict[str, Any] = {
        "InvoiceDate": ("InvoiceDate", "min"),
        "Items": ("StockCode", lambda s: sorted(set(s))),
    }
    if "CustomerID" in df.columns:
        agg_dict["CustomerID"] = ("CustomerID", "first")
    if "Country" in df.columns:
        agg_dict["Country"] = ("Country", "first")

    baskets = df.groupby("InvoiceNo", sort=False).agg(**agg_dict).reset_index()
    baskets["BasketSize"] = baskets["Items"].apply(len)
    baskets["ItemsJSON"] = baskets["Items"].apply(_to_json_array)
    baskets = baskets.sort_values(["InvoiceDate", "InvoiceNo"]).reset_index(drop=True)
    return baskets


def split_baskets_temporal(
    baskets_df: pd.DataFrame,
    val_start: str,
    test_start: str,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Chia giỏ hàng thành Train -> Validation -> Test theo mốc thời gian tường minh."""
    df = baskets_df.copy()
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    val_ts = pd.Timestamp(val_start)
    test_ts = pd.Timestamp(test_start)

    if not (val_ts < test_ts):
        raise ValueError("Mốc val_start phải nhỏ hơn test_start.")

    train_df = df[df["InvoiceDate"] < val_ts].copy().reset_index(drop=True)
    val_df = df[(df["InvoiceDate"] >= val_ts) & (df["InvoiceDate"] < test_ts)].copy().reset_index(drop=True)
    test_df = df[df["InvoiceDate"] >= test_ts].copy().reset_index(drop=True)

    return train_df, val_df, test_df


def validate_temporal_splits(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    val_start: str,
    test_start: str,
) -> Dict[str, Any]:
    """Kiểm tra tính hợp lệ và không chồng lấn giữa 3 tập Train, Validation, Test."""
    for name, part in [("Train", train_df), ("Validation", val_df), ("Test", test_df)]:
        if part is None or part.empty:
            raise ValueError(f"Tập {name} bị rỗng với mốc val_start={val_start}, test_start={test_start}.")

    val_ts = pd.Timestamp(val_start)
    test_ts = pd.Timestamp(test_start)

    train_max = pd.to_datetime(train_df["InvoiceDate"]).max()
    val_min = pd.to_datetime(val_df["InvoiceDate"]).min()
    val_max = pd.to_datetime(val_df["InvoiceDate"]).max()
    test_min = pd.to_datetime(test_df["InvoiceDate"]).min()

    if not (train_max < val_ts <= val_min and val_max < test_ts <= test_min):
        raise AssertionError(
            f"Vi phạm thứ tự thời gian: Train max={train_max}, Val=[{val_min}, {val_max}], Test min={test_min}"
        )

    inv_train = set(train_df["InvoiceNo"].astype(str))
    inv_val = set(val_df["InvoiceNo"].astype(str))
    inv_test = set(test_df["InvoiceNo"].astype(str))

    if (inv_train & inv_val) or (inv_val & inv_test) or (inv_train & inv_test):
        raise AssertionError("Phát hiện chồng lấn InvoiceNo giữa các tập Train, Validation, Test.")

    total_all = len(train_df) + len(val_df) + len(test_df)
    summary_table = pd.DataFrame(
        [
            {
                "Split": "Train",
                "StartDate": str(pd.to_datetime(train_df["InvoiceDate"]).min()),
                "EndDate": str(train_max),
                "TotalInvoices": int(len(train_df)),
                "SharePct": round(len(train_df) / total_all * 100, 2),
                "EligibleInvoices_ge2": int((train_df["BasketSize"] >= 2).sum()),
            },
            {
                "Split": "Validation",
                "StartDate": str(val_min),
                "EndDate": str(val_max),
                "TotalInvoices": int(len(val_df)),
                "SharePct": round(len(val_df) / total_all * 100, 2),
                "EligibleInvoices_ge2": int((val_df["BasketSize"] >= 2).sum()),
            },
            {
                "Split": "Test",
                "StartDate": str(test_min),
                "EndDate": str(pd.to_datetime(test_df["InvoiceDate"]).max()),
                "TotalInvoices": int(len(test_df)),
                "SharePct": round(len(test_df) / total_all * 100, 2),
                "EligibleInvoices_ge2": int((test_df["BasketSize"] >= 2).sum()),
            },
        ]
    )

    tr_row, va_row, te_row = summary_table.iloc[0], summary_table.iloc[1], summary_table.iloc[2]
    exact_rationale = (
        f"Chọn val_start='{val_start}' và test_start='{test_start}' dựa trên phân bố hóa đơn theo tháng: "
        f"Train ({tr_row['StartDate'][:10]} đến {tr_row['EndDate'][:10]}) gồm {tr_row['TotalInvoices']:,} hóa đơn "
        f"({tr_row['SharePct']:.2f}%, trong đó {tr_row['EligibleInvoices_ge2']:,} hóa đơn >= 2 sản phẩm) để học tập luật; "
        f"Validation ({va_row['StartDate'][:10]} đến {va_row['EndDate'][:10]}) gồm {va_row['TotalInvoices']:,} hóa đơn "
        f"({va_row['SharePct']:.2f}%, {va_row['EligibleInvoices_ge2']:,} hóa đơn >= 2 sản phẩm) để chọn ngưỡng tham số; "
        f"Test ({te_row['StartDate'][:10]} đến {te_row['EndDate'][:10]}) gồm {te_row['TotalInvoices']:,} hóa đơn "
        f"({te_row['SharePct']:.2f}%, {te_row['EligibleInvoices_ge2']:,} hóa đơn >= 2 sản phẩm) để đánh giá độc lập. "
        f"Lưu ý hạn chế mùa vụ: Train chỉ bao phủ đến hết tháng 09/2011 nên chưa quan sát trực tiếp đợt cao điểm "
        f"mua sắm cuối năm (tháng 11-12/2011) nằm trong tập Test."
    )

    return {
        "no_invoice_overlap": True,
        "strict_temporal_order": True,
        "split_summary_df": summary_table,
        "exact_split_rationale": exact_rationale,
    }


# ==============================================================================
# MỤC 3 & 4: KHAI PHÁ LUẬT KẾT HỢP & BASELINE BÁN CHẠY NHẤT
# ==============================================================================

def mine_association_rules(
    train_baskets_df: pd.DataFrame,
    min_support: float,
    min_confidence: float,
    min_lift: float,
    max_len: int = 3,
    single_consequent_only: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Khai phá tập mục phổ biến bằng FP-Growth và sinh luật kết hợp CHỈ từ tập Train."""
    if train_baskets_df.empty:
        raise ValueError("Tập train_baskets_df rỗng.")

    if "Items" in train_baskets_df.columns:
        transactions = [list(x) for x in train_baskets_df["Items"]]
    elif "ItemsJSON" in train_baskets_df.columns:
        transactions = [_parse_json_list(x) for x in train_baskets_df["ItemsJSON"]]
    else:
        raise ValueError("train_baskets_df cần có cột 'Items' hoặc 'ItemsJSON'.")

    te = TransactionEncoder()
    te_ary = te.fit(transactions).transform(transactions, sparse=True)
    ohe_df = pd.DataFrame.sparse.from_spmatrix(te_ary, columns=te.columns_)

    freq_itemsets = fpgrowth(
        ohe_df,
        min_support=min_support,
        use_colnames=True,
        max_len=max_len,
    )
    if freq_itemsets.empty:
        return pd.DataFrame(columns=["support", "itemsets", "length"]), pd.DataFrame()

    freq_itemsets["length"] = freq_itemsets["itemsets"].apply(len)
    freq_itemsets = freq_itemsets.sort_values(["support", "length"], ascending=[False, True]).reset_index(drop=True)

    rules = association_rules(
        freq_itemsets,
        metric="confidence",
        min_threshold=min_confidence,
    )
    if rules.empty:
        freq_export = freq_itemsets.copy()
        freq_export["itemsets"] = freq_export["itemsets"].apply(lambda s: _to_json_array(sorted(s)))
        return freq_export, pd.DataFrame()

    rules = rules[rules["lift"] >= min_lift].copy()
    if single_consequent_only:
        rules = rules[rules["consequents"].apply(len) == 1].copy()

    rules = rules.sort_values(["confidence", "lift", "support"], ascending=[False, False, False]).reset_index(drop=True)

    freq_export = freq_itemsets.copy()
    freq_export["itemsets"] = freq_export["itemsets"].apply(lambda s: _to_json_array(sorted(s)))

    rules_export = rules.copy()
    rules_export["antecedents"] = rules_export["antecedents"].apply(lambda s: _to_json_array(sorted(s)))
    rules_export["consequents"] = rules_export["consequents"].apply(lambda s: _to_json_array(sorted(s)))

    return freq_export, rules_export


def select_best_validation_config(
    tuning_df: pd.DataFrame,
    primary_metric: str = "val_hit_rate",
) -> Tuple[Dict[str, Any], str]:
    """Rút cấu hình siêu tham số tối ưu trực tiếp từ bảng đánh giá trên Validation."""
    if tuning_df is None or tuning_df.empty:
        raise ValueError("Bảng kết quả tuning_df trên Validation rỗng.")

    ranked = tuning_df.sort_values(
        by=[primary_metric, "val_coverage", "num_rules"],
        ascending=[False, False, True],
    ).reset_index(drop=True)

    best_row = ranked.iloc[0]
    best_cfg = {
        "min_support": float(best_row["min_support"]),
        "min_confidence": float(best_row["min_confidence"]),
        "min_lift": float(best_row["min_lift"]),
        "max_len": int(best_row.get("max_len", 3)),
        "single_consequent_only": True,
    }
    rationale = (
        f"Chọn cấu hình trực tiếp từ bảng đối chiếu Validation theo tiêu chí: "
        f"(1) tối đa hóa Hit Rate@N trên Validation, (2) ưu tiên Coverage cao hơn khi hòa, "
        f"(3) ưu tiên tập luật gọn hơn. Cấu hình được chọn đạt "
        f"min_support={best_cfg['min_support']}, min_confidence={best_cfg['min_confidence']}, "
        f"min_lift={best_cfg['min_lift']}, max_len={best_cfg['max_len']} với "
        f"Validation Hit Rate={best_row['val_hit_rate']:.4f} ({best_row['val_hit_rate']*100:.2f}%), "
        f"Coverage={best_row['val_coverage']:.4f} ({best_row['val_coverage']*100:.2f}%), "
        f"số luật={int(best_row['num_rules']):,}."
    )
    return best_cfg, rationale


def build_popular_items_baseline(
    train_baskets_df: pd.DataFrame,
    catalog_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """Tính danh sách sản phẩm phổ biến (Baseline bán chạy nhất) CHỈ từ tập Train."""
    if train_baskets_df.empty:
        raise ValueError("Tập train_baskets_df rỗng, không thể xây dựng Baseline.")

    if "Items" in train_baskets_df.columns:
        transactions = [list(x) for x in train_baskets_df["Items"]]
    elif "ItemsJSON" in train_baskets_df.columns:
        transactions = [_parse_json_list(x) for x in train_baskets_df["ItemsJSON"]]
    else:
        raise ValueError("train_baskets_df cần có cột 'Items' hoặc 'ItemsJSON'.")

    total_invoices = len(transactions)
    counts: Dict[str, int] = {}
    for basket in transactions:
        for code in set(basket):
            counts[code] = counts.get(code, 0) + 1

    popular_df = pd.DataFrame(
        [
            {
                "StockCode": code,
                "InvoiceCount": cnt,
                "Support": round(cnt / total_invoices, 6),
            }
            for code, cnt in counts.items()
        ]
    )
    popular_df = popular_df.sort_values(["InvoiceCount", "StockCode"], ascending=[False, True]).reset_index(drop=True)
    popular_df["Rank"] = np.arange(1, len(popular_df) + 1)

    if catalog_df is not None and not catalog_df.empty and {"StockCode", "Description"}.issubset(catalog_df.columns):
        popular_df = popular_df.merge(
            catalog_df[["StockCode", "Description", "DisplayLabel"]],
            on="StockCode",
            how="left",
        )
    return popular_df


# ==============================================================================
# BIÊN DỊCH LUẬT & HÀM GIAO TIẾP CHUẨN 2: RECOMMEND_PRODUCTS
# ==============================================================================

def compile_rules_for_fast_lookup(rules_df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Biên dịch bảng luật sang frozenset một lần và lưu cache theo SHA-256 nội dung."""
    if rules_df is None or rules_df.empty:
        return []

    required_rule_cols = {"antecedents", "consequents", "support", "confidence", "lift"}
    if not required_rule_cols.issubset(rules_df.columns):
        raise ValueError(f"rules_df thiếu các cột bắt buộc: {sorted(required_rule_cols - set(rules_df.columns))}")

    content_key = _compute_rules_content_hash(rules_df)
    if content_key in _COMPILED_RULES_CACHE:
        return _COMPILED_RULES_CACHE[content_key]

    compiled: List[Dict[str, Any]] = []
    for row in rules_df.itertuples(index=False):
        ant_list = _parse_json_list(row.antecedents)
        cons_list = _parse_json_list(row.consequents)
        if not ant_list or len(cons_list) != 1:
            continue
        ant_set = frozenset(ant_list)
        supp = float(row.support)
        conf = float(row.confidence)
        lift = float(row.lift)
        compiled.append(
            {
                "antecedents": ant_set,
                "consequent": cons_list[0],
                "support": supp,
                "confidence": conf,
                "lift": lift,
                "composite_score": conf * float(np.log1p(max(lift, 0.0))),
                "ant_label": ", ".join(sorted(ant_set)),
            }
        )

    if len(_COMPILED_RULES_CACHE) > 16:
        _COMPILED_RULES_CACHE.clear()
    _COMPILED_RULES_CACHE[content_key] = compiled
    return compiled


def _normalize_basket_against_catalog(
    basket_codes: Sequence[str],
    catalog_df: Optional[pd.DataFrame] = None,
) -> set:
    """Chuẩn hóa giỏ hàng đầu vào (khớp mã gốc hoặc mã chữ hoa trong catalog_df)."""
    raw_codes = (
        _parse_json_list(basket_codes)
        if isinstance(basket_codes, str)
        else [
            str(c).strip()
            for c in basket_codes
            if c is not None and str(c).strip() and str(c).strip().lower() not in {"nan", "none", "null"}
        ]
    )
    if not raw_codes:
        return set()

    if catalog_df is not None and not catalog_df.empty and "StockCode" in catalog_df.columns:
        valid_catalog_codes = set(catalog_df["StockCode"].astype(str).str.strip())
        valid_basket = set()
        for c in raw_codes:
            if c in valid_catalog_codes:
                valid_basket.add(c)
            elif c.upper() in valid_catalog_codes:
                valid_basket.add(c.upper())
        return valid_basket

    return {c.upper() if c.lower() != c else c for c in raw_codes}


def recommend_products(
    basket_codes: Sequence[str],
    rules_df: pd.DataFrame,
    catalog_df: pd.DataFrame,
    top_n: int = 5,
    ranking_strategy: Optional[str] = None,
) -> pd.DataFrame:
    """
    Gợi ý Top-N sản phẩm bán kèm từ tập luật kết hợp dựa trên giỏ hàng đầu vào.
    (Hàm giao tiếp chuẩn 2 dùng chung cho TV3, TV4 và TV5).

    Quy tắc xử lý:
    - Tự động chuẩn hóa chữ hoa/thường và bỏ qua các `StockCode` rỗng, không hợp lệ hoặc
      không tồn tại trong `catalog_df`.
    - Chỉ kích hoạt các luật có toàn bộ vế trái (`antecedents`) là tập con của giỏ đầu vào
      và vế phải (`consequents`) gồm đúng 1 sản phẩm chưa có trong giỏ hàng.
    - Khi nhiều luật cùng gợi ý một sản phẩm, giữ điểm cao nhất theo `ranking_strategy`
      (mặc định đọc từ `association_rules_meta.json`, fallback về `'composite'` đã chốt trên Validation).
    - Nếu không có luật phù hợp, giỏ rỗng hoặc `top_n <= 0`, trả về DataFrame rỗng đúng cấu trúc cột.

    Parameters
    ----------
    basket_codes : Sequence[str]
        Danh sách, tập hợp hoặc chuỗi JSON array chứa các mã `StockCode` hiện có trong giỏ hàng.
    rules_df : pd.DataFrame
        Bảng luật kết hợp từ `association_rules.csv` (bắt buộc có các cột
        `'antecedents'`, `'consequents'`, `'support'`, `'confidence'`, `'lift'`).
    catalog_df : pd.DataFrame
        Bảng danh mục sản phẩm từ `build_product_catalog()` (cột `'StockCode'`, `'Description'`, `'DisplayLabel'`).
    top_n : int, default=5
        Số lượng sản phẩm gợi ý tối đa cần trả về.
    ranking_strategy : {'composite', 'confidence_lift', 'lift_confidence'} or None, default=None
        Chiến lược xếp hạng sản phẩm gợi ý. Nếu `None`, tự động lấy chiến lược đã chốt
        trong `models/association_rules_meta.json` (mặc định `'composite'`).

    Returns
    -------
    pd.DataFrame
        Bảng Top-N sản phẩm gợi ý gồm 7 cột:
        `['StockCode', 'Description', 'DisplayLabel', 'support', 'confidence', 'lift', 'matched_antecedents']`.
        Trả về DataFrame rỗng đúng 7 cột nếu không có gợi ý phù hợp.

    Raises
    ------
    ValueError
        - Nếu `rules_df` không rỗng nhưng thiếu một trong các cột bắt buộc
          `{'antecedents', 'consequents', 'support', 'confidence', 'lift'}`.
        - Nếu `ranking_strategy` được truyền vào nhưng không thuộc
          `{'composite', 'confidence_lift', 'lift_confidence'}`.

    Examples
    --------
    >>> import pandas as pd
    >>> catalog = pd.DataFrame([
    ...     {"StockCode": "22697", "Description": "GREEN REGENCY TEACUP AND SAUCER",
    ...      "DisplayLabel": "22697 - GREEN REGENCY TEACUP AND SAUCER"},
    ...     {"StockCode": "22699", "Description": "ROSES REGENCY TEACUP AND SAUCER",
    ...      "DisplayLabel": "22699 - ROSES REGENCY TEACUP AND SAUCER"},
    ... ])
    >>> rules = pd.DataFrame([{
    ...     "antecedents": '["22697"]', "consequents": '["22699"]',
    ...     "support": 0.031, "confidence": 0.72, "lift": 15.4
    ... }])
    >>> recs = recommend_products(["22697"], rules, catalog, top_n=5)
    >>> recs[["StockCode", "confidence", "lift"]].to_dict(orient="records")
    [{'StockCode': '22699', 'confidence': 0.72, 'lift': 15.4}]
    """
    output_cols = [
        "StockCode",
        "Description",
        "DisplayLabel",
        "support",
        "confidence",
        "lift",
        "matched_antecedents",
    ]

    if ranking_strategy is None:
        active_strategy = _resolve_default_ranking_strategy()
    else:
        if ranking_strategy not in {"composite", "confidence_lift", "lift_confidence"}:
            raise ValueError(f"ranking_strategy không hợp lệ: {ranking_strategy}")
        active_strategy = ranking_strategy

    if top_n <= 0 or basket_codes is None or rules_df is None or rules_df.empty:
        return pd.DataFrame(columns=output_cols)

    valid_basket = _normalize_basket_against_catalog(basket_codes, catalog_df=catalog_df)
    if not valid_basket:
        return pd.DataFrame(columns=output_cols)

    compiled_rules = compile_rules_for_fast_lookup(rules_df)
    if not compiled_rules:
        return pd.DataFrame(columns=output_cols)

    candidate_scores: Dict[str, Dict[str, Any]] = {}

    for rule in compiled_rules:
        item = rule["consequent"]
        if item in valid_basket:
            continue
        if not rule["antecedents"].issubset(valid_basket):
            continue

        supp = rule["support"]
        conf = rule["confidence"]
        lift = rule["lift"]

        if active_strategy == "lift_confidence":
            score_tuple = (lift, conf, supp)
        elif active_strategy == "confidence_lift":
            score_tuple = (conf, lift, supp)
        else:
            score_tuple = (rule["composite_score"], conf, lift)

        prev = candidate_scores.get(item)
        if prev is None or score_tuple > prev["score_tuple"]:
            candidate_scores[item] = {
                "StockCode": item,
                "support": round(supp, 6),
                "confidence": round(conf, 6),
                "lift": round(lift, 6),
                "matched_antecedents": rule["ant_label"],
                "score_tuple": score_tuple,
            }

    if not candidate_scores:
        return pd.DataFrame(columns=output_cols)

    ranked = sorted(
        candidate_scores.values(),
        key=lambda x: (-x["score_tuple"][0], -x["score_tuple"][1], -x["score_tuple"][2], x["StockCode"]),
    )[:top_n]

    rec_df = pd.DataFrame(ranked).drop(columns=["score_tuple"])

    if catalog_df is not None and not catalog_df.empty:
        cat_cols = [c for c in ["StockCode", "Description", "DisplayLabel"] if c in catalog_df.columns]
        rec_df = rec_df.merge(catalog_df[cat_cols], on="StockCode", how="left")
    if "Description" not in rec_df.columns:
        rec_df["Description"] = rec_df["StockCode"]
    else:
        rec_df["Description"] = rec_df["Description"].fillna(rec_df["StockCode"])
    if "DisplayLabel" not in rec_df.columns:
        rec_df["DisplayLabel"] = rec_df["StockCode"] + " - " + rec_df["Description"]
    else:
        rec_df["DisplayLabel"] = rec_df["DisplayLabel"].fillna(rec_df["StockCode"] + " - " + rec_df["Description"])

    return rec_df[output_cols].reset_index(drop=True)


def get_baseline_recommendations(
    basket_codes: Sequence[str],
    popular_items: Union[pd.DataFrame, Sequence[str]],
    top_n: int = 5,
) -> List[str]:
    """Lấy Top-N sản phẩm gợi ý từ Baseline bán chạy nhất sau khi loại sản phẩm đã có trong giỏ."""
    if top_n <= 0:
        return []
    raw_items = (
        _parse_json_list(basket_codes)
        if isinstance(basket_codes, str)
        else [str(c).strip() for c in basket_codes if c is not None and str(c).strip()]
    )
    basket_set = set(raw_items) | {c.upper() for c in raw_items}

    if isinstance(popular_items, pd.DataFrame):
        if "StockCode" not in popular_items.columns:
            raise ValueError("popular_items DataFrame thiếu cột 'StockCode'.")
        ranked_codes = popular_items["StockCode"].astype(str).str.strip().tolist()
    else:
        ranked_codes = [str(c).strip() for c in popular_items if str(c).strip()]

    recs: List[str] = []
    for code in ranked_codes:
        if code not in basket_set and code.upper() not in basket_set:
            recs.append(code)
            if len(recs) >= top_n:
                break
    return recs


def recommend_products_hybrid(
    basket_codes: Sequence[str],
    rules_df: pd.DataFrame,
    popular_items: Union[pd.DataFrame, Sequence[str]],
    catalog_df: pd.DataFrame,
    top_n: int = 5,
    ranking_strategy: Optional[str] = None,
) -> pd.DataFrame:
    """
    Mô hình lai (Hybrid Fallback - chỉ dùng cho phân tích bổ sung, tách biệt khỏi mô hình chính):
    Ưu tiên gợi ý từ luật kết hợp; nếu chưa đủ `top_n` thì điền thêm từ Baseline bán chạy nhất.
    """
    base_cols = [
        "StockCode", "Description", "DisplayLabel",
        "support", "confidence", "lift", "matched_antecedents", "source",
    ]
    if top_n <= 0:
        return pd.DataFrame(columns=base_cols)

    ar_df = recommend_products(
        basket_codes,
        rules_df=rules_df,
        catalog_df=catalog_df,
        top_n=top_n,
        ranking_strategy=ranking_strategy,
    )
    if not ar_df.empty:
        ar_df = ar_df.copy()
        ar_df["source"] = "AssociationRule"
    else:
        ar_df = pd.DataFrame(columns=base_cols)

    if len(ar_df) >= top_n:
        return ar_df[base_cols].head(top_n).reset_index(drop=True)

    raw_codes = _parse_json_list(basket_codes) if isinstance(basket_codes, str) else [str(c).strip() for c in basket_codes]
    existing_codes = set(raw_codes) | {c.upper() for c in raw_codes} | set(ar_df["StockCode"].tolist())
    needed = top_n - len(ar_df)
    fallback_codes = get_baseline_recommendations(list(existing_codes), popular_items=popular_items, top_n=needed)

    if not fallback_codes:
        return ar_df[base_cols].reset_index(drop=True)

    fb_rows = []
    pop_supp_map = {}
    if isinstance(popular_items, pd.DataFrame) and {"StockCode", "Support"}.issubset(popular_items.columns):
        pop_supp_map = dict(zip(popular_items["StockCode"].astype(str), popular_items["Support"].astype(float)))

    for code in fallback_codes:
        fb_rows.append(
            {
                "StockCode": code,
                "support": round(pop_supp_map.get(code, 0.0), 6),
                "confidence": np.nan,
                "lift": np.nan,
                "matched_antecedents": "PopularFallback",
                "source": "PopularFallback",
            }
        )
    fb_df = pd.DataFrame(fb_rows)
    if catalog_df is not None and not catalog_df.empty:
        cat_cols = [c for c in ["StockCode", "Description", "DisplayLabel"] if c in catalog_df.columns]
        fb_df = fb_df.merge(catalog_df[cat_cols], on="StockCode", how="left")
    fb_df["Description"] = fb_df.get("Description", fb_df["StockCode"]).fillna(fb_df["StockCode"])
    fb_df["DisplayLabel"] = fb_df.get("DisplayLabel", fb_df["StockCode"] + " - " + fb_df["Description"]).fillna(
        fb_df["StockCode"] + " - " + fb_df["Description"]
    )

    combined = pd.concat([ar_df[base_cols], fb_df[base_cols]], ignore_index=True)
    return combined.head(top_n).reset_index(drop=True)


# ==============================================================================
# MỤC 5: TẠO TẬP ĐÁNH GIÁ CỐ ĐỊNH, ĐÁNH GIÁ CHIẾN LƯỢC XẾP HẠNG & ĐA NGƯỠNG N
# ==============================================================================

def create_fixed_evaluation_split(
    baskets_df: pd.DataFrame,
    dataset_split: str,
    random_state: int = RANDOM_STATE,
) -> pd.DataFrame:
    """
    Tạo tập đánh giá cố định từ giỏ hàng Validation hoặc Test:
    Chỉ giữ hóa đơn có >= 2 sản phẩm và ẩn 1 sản phẩm bằng hạt giống tái lập
    SHA-256(f"{random_state}:{InvoiceNo}") theo từng hóa đơn.
    """
    if baskets_df.empty:
        return pd.DataFrame(columns=["InvoiceNo", "HiddenProduct", CANONICAL_OBSERVED_COL, "DatasetSplit"])

    rows = []
    for row in baskets_df.itertuples(index=False):
        inv_no = str(row.InvoiceNo).strip()
        items = sorted(set(_parse_json_list(getattr(row, "Items", None) or getattr(row, "ItemsJSON", None))))
        if len(items) < 2:
            continue
        inv_rng = np.random.default_rng(_deterministic_invoice_seed(inv_no, base_seed=random_state))
        hidden_idx = int(inv_rng.integers(0, len(items)))
        hidden_product = items[hidden_idx]
        observed_basket = [it for i, it in enumerate(items) if i != hidden_idx]
        rows.append(
            {
                "InvoiceNo": inv_no,
                "HiddenProduct": hidden_product,
                CANONICAL_OBSERVED_COL: _to_json_array(observed_basket),
                "DatasetSplit": dataset_split,
            }
        )

    return pd.DataFrame(rows)


def _get_observed_basket_series(df: pd.DataFrame) -> pd.Series:
    """Lấy cột giỏ đầu vào chuẩn `ObservedBasket` (tương thích ngược nếu có cột cũ `InputBasket`)."""
    if CANONICAL_OBSERVED_COL in df.columns:
        return df[CANONICAL_OBSERVED_COL]
    if "InputBasket" in df.columns:
        return df["InputBasket"]
    raise ValueError(f"Thiếu cột giỏ đầu vào '{CANONICAL_OBSERVED_COL}' trong dữ liệu đánh giá.")


def evaluate_recommendations(
    fixed_eval_df: pd.DataFrame,
    rules_df: pd.DataFrame,
    popular_items: Union[pd.DataFrame, Sequence[str]],
    catalog_df: pd.DataFrame,
    top_n: int = 5,
    ranking_strategy: Optional[str] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Đánh giá công bằng mô hình luật kết hợp và Baseline trên cùng bộ hóa đơn cố định."""
    active_strategy = ranking_strategy or _resolve_default_ranking_strategy()
    eval_cols = [
        "InvoiceNo",
        "HiddenProduct",
        CANONICAL_OBSERVED_COL,
        "RecommendedTopN",
        "BaselineTopN",
        "ModelHit",
        "BaselineHit",
        "DatasetSplit",
        "N",
    ]
    if fixed_eval_df is None or fixed_eval_df.empty:
        summary = {
            "eligible_invoices": 0,
            "model_hits": 0,
            "baseline_hits": 0,
            "model_hit_rate": 0.0,
            "baseline_hit_rate": 0.0,
            "coverage_rate": 0.0,
            "avg_model_recs": 0.0,
            "avg_baseline_recs": 0.0,
            "ranking_strategy": active_strategy,
            "N": int(top_n),
            "message": "Không có hóa đơn hợp lệ để đánh giá.",
        }
        return pd.DataFrame(columns=eval_cols), summary

    compile_rules_for_fast_lookup(rules_df)

    obs_series = _get_observed_basket_series(fixed_eval_df)
    records = []
    has_rule_count = 0
    total_model_recs = 0
    total_baseline_recs = 0

    for idx, row in enumerate(fixed_eval_df.itertuples(index=False)):
        inv_no = str(row.InvoiceNo).strip()
        hidden = str(row.HiddenProduct).strip()
        obs_list = _parse_json_list(obs_series.iloc[idx])
        split_name = str(getattr(row, "DatasetSplit", "unknown")).strip()

        rec_df = recommend_products(
            obs_list,
            rules_df=rules_df,
            catalog_df=catalog_df,
            top_n=top_n,
            ranking_strategy=active_strategy,
        )
        rec_top_n = rec_df["StockCode"].tolist() if not rec_df.empty else []
        if len(rec_top_n) > 0:
            has_rule_count += 1
        total_model_recs += len(rec_top_n)

        base_top_n = get_baseline_recommendations(obs_list, popular_items=popular_items, top_n=top_n)
        total_baseline_recs += len(base_top_n)

        model_hit = 1 if hidden in rec_top_n else 0
        baseline_hit = 1 if hidden in base_top_n else 0

        records.append(
            {
                "InvoiceNo": inv_no,
                "HiddenProduct": hidden,
                CANONICAL_OBSERVED_COL: _to_json_array(obs_list),
                "RecommendedTopN": _to_json_array(rec_top_n),
                "BaselineTopN": _to_json_array(base_top_n),
                "ModelHit": model_hit,
                "BaselineHit": baseline_hit,
                "DatasetSplit": split_name,
                "N": int(top_n),
            }
        )

    result_df = pd.DataFrame(records)[eval_cols]
    m_total = len(result_df)
    model_hits = int(result_df["ModelHit"].sum())
    baseline_hits = int(result_df["BaselineHit"].sum())

    summary = {
        "eligible_invoices": m_total,
        "model_hits": model_hits,
        "baseline_hits": baseline_hits,
        "model_hit_rate": round(model_hits / m_total, 6) if m_total > 0 else 0.0,
        "baseline_hit_rate": round(baseline_hits / m_total, 6) if m_total > 0 else 0.0,
        "coverage_rate": round(has_rule_count / m_total, 6) if m_total > 0 else 0.0,
        "avg_model_recs": round(total_model_recs / m_total, 2) if m_total > 0 else 0.0,
        "avg_baseline_recs": round(total_baseline_recs / m_total, 2) if m_total > 0 else 0.0,
        "ranking_strategy": active_strategy,
        "N": int(top_n),
    }
    return result_df, summary


def evaluate_ranking_strategies_on_validation(
    val_fixed_df: pd.DataFrame,
    rules_df: pd.DataFrame,
    popular_items: Union[pd.DataFrame, Sequence[str]],
    catalog_df: pd.DataFrame,
    top_n: int = 5,
    strategies: Sequence[str] = ("composite", "confidence_lift", "lift_confidence"),
) -> Tuple[pd.DataFrame, str]:
    """So sánh các chiến lược xếp hạng trên tập Validation để chọn chiến lược tối ưu."""
    rows = []
    for strat in strategies:
        _, summary = evaluate_recommendations(
            fixed_eval_df=val_fixed_df,
            rules_df=rules_df,
            popular_items=popular_items,
            catalog_df=catalog_df,
            top_n=top_n,
            ranking_strategy=strat,
        )
        rows.append(summary)

    strategy_df = pd.DataFrame(rows).sort_values(
        by=["model_hit_rate", "coverage_rate"],
        ascending=[False, False],
    ).reset_index(drop=True)
    best_strategy = str(strategy_df.iloc[0]["ranking_strategy"])
    return strategy_df, best_strategy


def evaluate_across_multiple_n(
    fixed_eval_df: pd.DataFrame,
    rules_df: pd.DataFrame,
    popular_items: Union[pd.DataFrame, Sequence[str]],
    catalog_df: pd.DataFrame,
    n_values: Sequence[int] = (3, 5, 10),
    ranking_strategy: Optional[str] = None,
) -> pd.DataFrame:
    """Đánh giá mô hình và Baseline trên nhiều mốc Top-N (ví dụ N = 3, 5, 10)."""
    rows = []
    for n in n_values:
        _, summary = evaluate_recommendations(
            fixed_eval_df=fixed_eval_df,
            rules_df=rules_df,
            popular_items=popular_items,
            catalog_df=catalog_df,
            top_n=int(n),
            ranking_strategy=ranking_strategy,
        )
        rows.append(summary)
    return pd.DataFrame(rows)


# ==============================================================================
# HÀM GIAO TIẾP CHUẨN 3: EVALUATE_SINGLE_INVOICE (TÍNH NĂNG B - TRANG 3)
# ==============================================================================

def evaluate_single_invoice(
    invoice_no: str,
    test_baskets_df: pd.DataFrame,
    rules_df: pd.DataFrame,
    popular_items: Union[pd.DataFrame, Sequence[str]],
    catalog_df: pd.DataFrame,
    top_n: int = 5,
    ranking_strategy: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Thử gợi ý trên một hóa đơn thật từ tập Test cố định và đối chiếu trực tiếp với
    Baseline bán chạy nhất (Hàm giao tiếp chuẩn 3 phục vụ Tính năng B trên Trang 3).

    Quy tắc xử lý:
    - Đọc trực tiếp `HiddenProduct` và `ObservedBasket` đã tạo cố định trong `test_baskets_df`
      (lọc từ `recommendation_evaluation.csv` với `DatasetSplit == 'test'`); tuyệt đối không
      chọn ngẫu nhiên lại sản phẩm bị ẩn bên trong hàm.
    - Gọi `recommend_products()` để lấy Top-N gợi ý từ mô hình luật kết hợp và
      `get_baseline_recommendations()` để lấy Top-N sản phẩm bán chạy từ tập Train.
    - Kiểm tra `HiddenProduct` có nằm trong từng danh sách Top-N hay không (`ModelHit`, `BaselineHit` ∈ `{0, 1}`).

    Parameters
    ----------
    invoice_no : str
        Mã hóa đơn (`InvoiceNo`) cần kiểm tra trong tập đánh giá `Test` cố định.
    test_baskets_df : pd.DataFrame
        Bảng dữ liệu đánh giá `Test` cố định (bắt buộc chứa `'InvoiceNo'`, `'HiddenProduct'`,
        và `'ObservedBasket'`).
    rules_df : pd.DataFrame
        Bảng luật kết hợp huấn luyện từ tập `Train`.
    popular_items : pd.DataFrame or Sequence[str]
        Bảng hoặc danh sách thứ tự sản phẩm phổ biến từ tập `Train` (`popular_items.csv`).
    catalog_df : pd.DataFrame
        Bảng danh mục sản phẩm chuẩn hóa từ `build_product_catalog()`.
    top_n : int, default=5
        Số lượng sản phẩm gợi ý Top-N cần đối chiếu.
    ranking_strategy : {'composite', 'confidence_lift', 'lift_confidence'} or None, default=None
        Chiến lược xếp hạng áp dụng cho mô hình luật kết hợp; nếu `None` sẽ tự đọc từ metadata.

    Returns
    -------
    Dict[str, Any]
        Từ điển kết quả gồm 12 khóa:
        - `'InvoiceNo'` (`str`): Mã hóa đơn được kiểm tra.
        - `'HiddenProduct'` (`str`): Mã `StockCode` mục tiêu bị ẩn.
        - `'HiddenProductDescription'` (`str`): Tên sản phẩm bị ẩn.
        - `'HiddenProductDisplayLabel'` (`str`): Nhãn đầy đủ `"{StockCode} - {Description}"`.
        - `'ObservedBasket'` (`List[str]`): Danh sách mã sản phẩm đầu vào của giỏ hàng.
        - `'ObservedBasketDetail'` (`List[Dict[str, str]]`): Chi tiết mã & tên từng sản phẩm đầu vào.
        - `'RecommendedTopN'` (`List[str]`): Danh sách mã Top-N do mô hình luật kết hợp gợi ý.
        - `'RecommendedTopNDetail'` (`pd.DataFrame`): Bảng chi tiết gợi ý kèm `support`, `confidence`, `lift`.
        - `'BaselineTopN'` (`List[str]`): Danh sách mã Top-N do Baseline bán chạy nhất gợi ý.
        - `'BaselineTopNDetail'` (`pd.DataFrame`): Bảng chi tiết thứ hạng Baseline.
        - `'ModelHit'` (`int`): `1` nếu trúng `HiddenProduct`, `0` nếu trượt.
        - `'BaselineHit'` (`int`): `1` nếu Baseline trúng `HiddenProduct`, `0` nếu trượt.
        - `'N'` (`int`): Giá trị `top_n` đã đánh giá.

    Raises
    ------
    ValueError
        - Nếu `test_baskets_df` là `None` hoặc rỗng.
        - Nếu `test_baskets_df` thiếu cột `'InvoiceNo'`, `'HiddenProduct'` hoặc `'ObservedBasket'`.
        - Nếu `top_n <= 0`.
    KeyError
        - Nếu không tìm thấy `invoice_no` trong tập đánh giá `Test` cố định.

    Examples
    --------
    >>> import json, pandas as pd
    >>> catalog = pd.DataFrame([
    ...     {"StockCode": "A", "Description": "Item A", "DisplayLabel": "A - Item A"},
    ...     {"StockCode": "B", "Description": "Item B", "DisplayLabel": "B - Item B"},
    ...     {"StockCode": "C", "Description": "Item C", "DisplayLabel": "C - Item C"},
    ... ])
    >>> rules = pd.DataFrame([{
    ...     "antecedents": '["A"]', "consequents": '["B"]',
    ...     "support": 0.05, "confidence": 0.65, "lift": 3.2
    ... }])
    >>> popular = pd.DataFrame([{"StockCode": "C"}, {"StockCode": "B"}])
    >>> test_eval = pd.DataFrame([{
    ...     "InvoiceNo": "573744", "HiddenProduct": "B",
    ...     "ObservedBasket": json.dumps(["A"]), "DatasetSplit": "test"
    ... }])
    >>> out = evaluate_single_invoice("573744", test_eval, rules, popular, catalog, top_n=1)
    >>> (out["ModelHit"], out["BaselineHit"])
    (1, 0)
    """
    if test_baskets_df is None or not isinstance(test_baskets_df, pd.DataFrame) or test_baskets_df.empty:
        raise ValueError("Dữ liệu đánh giá test_baskets_df rỗng hoặc không hợp lệ.")

    if top_n <= 0:
        raise ValueError(f"Tham số top_n phải lớn hơn 0 (nhận được: {top_n}).")

    obs_col = CANONICAL_OBSERVED_COL if CANONICAL_OBSERVED_COL in test_baskets_df.columns else (
        "InputBasket" if "InputBasket" in test_baskets_df.columns else CANONICAL_OBSERVED_COL
    )
    required_cols = {"InvoiceNo", "HiddenProduct", obs_col}
    missing = required_cols - set(test_baskets_df.columns)
    if missing:
        raise ValueError(
            "test_baskets_df phải là dữ liệu đánh giá Test cố định có chứa các cột "
            f"{sorted(required_cols)} (thiếu: {sorted(missing)})."
        )

    df_eval = test_baskets_df.copy()
    if "DatasetSplit" in df_eval.columns:
        df_eval = df_eval[df_eval["DatasetSplit"].astype(str).str.lower() == "test"].copy()

    target_inv = str(invoice_no).strip()
    matched = df_eval[df_eval["InvoiceNo"].astype(str).str.strip() == target_inv]
    if matched.empty:
        raise KeyError(f"Không tìm thấy InvoiceNo='{target_inv}' trong tập đánh giá Test cố định.")

    row = matched.iloc[0]
    hidden_code = str(row["HiddenProduct"]).strip()
    observed_codes = _parse_json_list(row[obs_col])

    desc_map: Dict[str, str] = {}
    label_map: Dict[str, str] = {}
    if catalog_df is not None and not catalog_df.empty and "StockCode" in catalog_df.columns:
        cat_clean = catalog_df.copy()
        cat_clean["StockCode"] = cat_clean["StockCode"].astype(str).str.strip()
        if "Description" in cat_clean.columns:
            desc_map = dict(zip(cat_clean["StockCode"], cat_clean["Description"].astype(str)))
        if "DisplayLabel" in cat_clean.columns:
            label_map = dict(zip(cat_clean["StockCode"], cat_clean["DisplayLabel"].astype(str)))

    model_rec_df = recommend_products(
        basket_codes=observed_codes,
        rules_df=rules_df,
        catalog_df=catalog_df,
        top_n=top_n,
        ranking_strategy=ranking_strategy,
    )
    model_top_codes = model_rec_df["StockCode"].tolist() if not model_rec_df.empty else []

    baseline_top_codes = get_baseline_recommendations(
        basket_codes=observed_codes,
        popular_items=popular_items,
        top_n=top_n,
    )
    baseline_df = pd.DataFrame(
        [
            {
                "Rank": idx + 1,
                "StockCode": code,
                "Description": desc_map.get(code, code),
                "DisplayLabel": label_map.get(code, f"{code} - {desc_map.get(code, code)}"),
            }
            for idx, code in enumerate(baseline_top_codes)
        ]
    )

    observed_items_detail = [
        {
            "StockCode": code,
            "Description": desc_map.get(code, code),
            "DisplayLabel": label_map.get(code, f"{code} - {desc_map.get(code, code)}"),
        }
        for code in observed_codes
    ]

    model_hit = int(hidden_code in model_top_codes)
    baseline_hit = int(hidden_code in baseline_top_codes)

    return {
        "InvoiceNo": target_inv,
        "HiddenProduct": hidden_code,
        "HiddenProductDescription": desc_map.get(hidden_code, hidden_code),
        "HiddenProductDisplayLabel": label_map.get(hidden_code, f"{hidden_code} - {desc_map.get(hidden_code, hidden_code)}"),
        CANONICAL_OBSERVED_COL: observed_codes,
        "ObservedBasketDetail": observed_items_detail,
        "RecommendedTopN": model_top_codes,
        "RecommendedTopNDetail": model_rec_df,
        "BaselineTopN": baseline_top_codes,
        "BaselineTopNDetail": baseline_df,
        "ModelHit": model_hit,
        "BaselineHit": baseline_hit,
        "N": int(top_n),
    }


# ==============================================================================
# HÀM XUẤT ARTIFACT BÀN GIAO (KHÔNG CHỨA NGƯỠNG VIẾT CỨNG TRONG MÃ NGUỒN)
# ==============================================================================

def export_tv3_artifacts(
    val_start: str,
    test_start: str,
    min_support: float,
    min_confidence: float,
    min_lift: float,
    max_len: int,
    ranking_strategy: str,
    retail_parquet_path: Path = DEFAULT_RETAIL_PARQUET,
    case_policy: str = "merge_matching_description",
    remove_non_product_codes: bool = True,
    top_n: int = 5,
    eval_n_values: Sequence[int] = (3, 5, 10),
    random_state: int = RANDOM_STATE,
    tuning_history: Optional[List[Dict[str, Any]]] = None,
    ranking_strategy_history: Optional[List[Dict[str, Any]]] = None,
    selection_rationale: str = "",
) -> Dict[str, Any]:
    """
    Thực thi quy trình xuất đủ 9 tệp bàn giao của TV3 dựa trên các mốc chia và
    siêu tham số đã được kiểm định & truyền tường minh từ quá trình đánh giá trên Validation.
    """
    if not Path(retail_parquet_path).exists():
        raise FileNotFoundError(f"Không tìm thấy tệp dữ liệu sạch: {retail_parquet_path}")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    df_retail = pd.read_parquet(retail_parquet_path)

    # 1. Kiểm tra dữ liệu, chuẩn hóa mã hoa/thường, lọc mã phi hàng hóa & tạo catalog
    quality_report = inspect_retail_data_quality(
        df_retail,
        case_policy=case_policy,
        remove_non_product_codes=remove_non_product_codes,
    )
    catalog_df = build_product_catalog(
        df_retail,
        case_policy=case_policy,
        remove_non_product_codes=remove_non_product_codes,
    )
    catalog_df.to_csv(DEFAULT_CATALOG_CSV, index=False, encoding="utf-8-sig")

    # 2. Tạo giỏ hàng và chia theo thời gian + kiểm tra không chồng lấn
    baskets_df = create_invoice_baskets(
        df_retail,
        case_policy=case_policy,
        remove_non_product_codes=remove_non_product_codes,
    )
    train_df, val_df, test_df = split_baskets_temporal(baskets_df, val_start=val_start, test_start=test_start)
    split_check = validate_temporal_splits(train_df, val_df, test_df, val_start=val_start, test_start=test_start)

    export_basket_cols = [
        c for c in ["InvoiceNo", "InvoiceDate", "CustomerID", "Country", "BasketSize", "ItemsJSON"]
        if c in train_df.columns
    ]
    train_df[export_basket_cols].to_csv(DEFAULT_TRAIN_BASKETS_CSV, index=False, encoding="utf-8-sig")
    val_df[export_basket_cols].to_csv(DEFAULT_VAL_BASKETS_CSV, index=False, encoding="utf-8-sig")
    test_df[export_basket_cols].to_csv(DEFAULT_TEST_BASKETS_CSV, index=False, encoding="utf-8-sig")

    # 3. Xây dựng Baseline từ Train và bộ đánh giá cố định (seed theo từng InvoiceNo)
    popular_df = build_popular_items_baseline(train_df, catalog_df=catalog_df)
    popular_df.to_csv(DEFAULT_POPULAR_CSV, index=False, encoding="utf-8-sig")

    val_fixed_df = create_fixed_evaluation_split(val_df, dataset_split="validation", random_state=random_state)
    test_fixed_df = create_fixed_evaluation_split(test_df, dataset_split="test", random_state=random_state)

    # 4. Khai phá luật kết hợp trên Train (vế phải đúng 1 sản phẩm)
    freq_df, rules_df = mine_association_rules(
        train_df,
        min_support=min_support,
        min_confidence=min_confidence,
        min_lift=min_lift,
        max_len=max_len,
        single_consequent_only=True,
    )
    freq_df.to_csv(DEFAULT_ITEMSETS_CSV, index=False, encoding="utf-8-sig")
    rules_df.to_csv(DEFAULT_RULES_CSV, index=False, encoding="utf-8-sig")

    # 5. Đánh giá tại N chính thức (N=5) và đa ngưỡng N=(3, 5, 10)
    val_eval_df, val_summary = evaluate_recommendations(
        val_fixed_df,
        rules_df=rules_df,
        popular_items=popular_df,
        catalog_df=catalog_df,
        top_n=top_n,
        ranking_strategy=ranking_strategy,
    )
    test_eval_df, test_summary = evaluate_recommendations(
        test_fixed_df,
        rules_df=rules_df,
        popular_items=popular_df,
        catalog_df=catalog_df,
        top_n=top_n,
        ranking_strategy=ranking_strategy,
    )

    val_multi_n = evaluate_across_multiple_n(
        val_fixed_df,
        rules_df=rules_df,
        popular_items=popular_df,
        catalog_df=catalog_df,
        n_values=eval_n_values,
        ranking_strategy=ranking_strategy,
    ).to_dict(orient="records")
    test_multi_n = evaluate_across_multiple_n(
        test_fixed_df,
        rules_df=rules_df,
        popular_items=popular_df,
        catalog_df=catalog_df,
        n_values=eval_n_values,
        ranking_strategy=ranking_strategy,
    ).to_dict(orient="records")

    combined_eval_df = pd.concat([val_eval_df, test_eval_df], ignore_index=True)
    combined_eval_df.to_csv(DEFAULT_EVAL_CSV, index=False, encoding="utf-8-sig")

    # 6. Lưu association_rules_meta.json
    metadata = {
        "algorithm": "FP-Growth",
        "random_state": random_state,
        "hidden_product_seed_strategy": (
            f"Sử dụng random_state={random_state} làm hạt giống gốc kết hợp hàm băm "
            "SHA-256('42:<InvoiceNo>') để chọn 1 sản phẩm bị ẩn cố định cho mỗi hóa đơn, "
            "đảm bảo tái lập 100% và bất biến với thứ tự sắp xếp hóa đơn."
        ),
        "observed_basket_column_name": CANONICAL_OBSERVED_COL,
        "top_n": int(top_n),
        "primary_top_n": int(top_n),
        "evaluated_n_values": [int(n) for n in eval_n_values],
        "stockcode_case_normalization": quality_report["case_variant_report"],
        "non_product_code_filtering": {
            "enabled": bool(remove_non_product_codes),
            "exact_codes_filtered": sorted(NON_PRODUCT_EXACT_CODES),
            "code_prefixes_filtered": list(NON_PRODUCT_CODE_PREFIXES),
            "codes_found_and_removed": quality_report["non_product_codes_found"],
            "rows_removed_count": quality_report["non_product_rows_removed"],
        },
        "catalog_normalization_rule": (
            "Loại bỏ dòng thiếu StockCode và mã phi hàng hóa; chuẩn hóa biến thể chữ hoa/thường theo "
            f"chính sách '{case_policy}'; chọn Description hợp lệ xuất hiện nhiều nhất (mode) cho mỗi "
            "StockCode; DisplayLabel = '{StockCode} - {Description}'."
        ),
        "design_decisions_and_limitations": {
            "single_item_baskets_in_train": (
                "Giữ toàn bộ hóa đơn hàng hóa hợp lệ (kể cả hóa đơn 1 sản phẩm) trong Train để phản ánh đúng "
                "Support thực tế trên toàn bộ giao dịch; chỉ lọc hóa đơn >= 2 sản phẩm khi đánh giá Hit Rate@N."
            ),
            "single_consequent_rules_only": (
                "Chỉ giữ luật có đúng 1 sản phẩm ở vế phải (len(consequents) == 1) để Support, Confidence "
                "và Lift hiển thị trên giao diện phản ánh chính xác sản phẩm được gợi ý."
            ),
            "seasonal_limitation": (
                "Tập Train kết thúc vào cuối tháng 09/2011 nên chưa quan sát giai đoạn cao điểm mua sắm "
                "cuối năm (tháng 11-12/2011) thuộc tập Test; đây là một hạn chế mùa vụ cần nêu trong RQ3."
            ),
        },
        "split_boundaries": {
            "val_start": val_start,
            "test_start": test_start,
            "split_rationale": split_check["exact_split_rationale"],
            "no_invoice_overlap": split_check["no_invoice_overlap"],
            "strict_temporal_order": split_check["strict_temporal_order"],
        },
        "splits": {
            "train": {
                "start_date": str(train_df["InvoiceDate"].min()),
                "end_date": str(train_df["InvoiceDate"].max()),
                "total_invoices": int(len(train_df)),
                "eligible_invoices_ge2": int((train_df["BasketSize"] >= 2).sum()),
            },
            "validation": {
                "start_date": str(val_df["InvoiceDate"].min()),
                "end_date": str(val_df["InvoiceDate"].max()),
                "total_invoices": int(len(val_df)),
                "eligible_invoices_ge2": int(val_summary["eligible_invoices"]),
            },
            "test": {
                "start_date": str(test_df["InvoiceDate"].min()),
                "end_date": str(test_df["InvoiceDate"].max()),
                "total_invoices": int(len(test_df)),
                "eligible_invoices_ge2": int(test_summary["eligible_invoices"]),
            },
        },
        "selected_hyperparameters": {
            "min_support": float(min_support),
            "min_confidence": float(min_confidence),
            "min_lift": float(min_lift),
            "max_len": int(max_len),
            "ranking_strategy": ranking_strategy,
            "single_consequent_only": True,
            "selection_criterion": "Maximize Validation Hit Rate@N -> tie-break by Validation Coverage -> fewer rules",
            "selection_rationale": selection_rationale,
        },
        "validation_tuning_history": tuning_history or [],
        "validation_ranking_strategy_history": ranking_strategy_history or [],
        "evaluation_metrics": {
            "validation": val_summary,
            "test": test_summary,
        },
        "multi_n_evaluation": {
            "validation": val_multi_n,
            "test": test_multi_n,
        },
        "artifact_counts": {
            "product_catalog": int(len(catalog_df)),
            "frequent_itemsets": int(len(freq_df)),
            "association_rules": int(len(rules_df)),
            "popular_items": int(len(popular_df)),
        },
    }

    with open(DEFAULT_META_JSON, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    return metadata


def verify_deliverable_artifacts(project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    """Kiểm tra sự tồn tại và số bản ghi của toàn bộ 9 tệp bàn giao TV3."""
    expected_files = [
        ("product_catalog.csv", PROCESSED_DIR / "product_catalog.csv"),
        ("train_baskets.csv", PROCESSED_DIR / "train_baskets.csv"),
        ("validation_baskets.csv", PROCESSED_DIR / "validation_baskets.csv"),
        ("test_baskets.csv", PROCESSED_DIR / "test_baskets.csv"),
        ("frequent_itemsets.csv", PROCESSED_DIR / "frequent_itemsets.csv"),
        ("association_rules.csv", PROCESSED_DIR / "association_rules.csv"),
        ("popular_items.csv", PROCESSED_DIR / "popular_items.csv"),
        ("recommendation_evaluation.csv", PROCESSED_DIR / "recommendation_evaluation.csv"),
        ("association_rules_meta.json", MODELS_DIR / "association_rules_meta.json"),
    ]

    rows = []
    for name, path in expected_files:
        exists = path.exists()
        size_kb = round(path.stat().st_size / 1024, 2) if exists else 0.0
        row_count = None
        if exists and path.suffix == ".csv":
            row_count = int(len(pd.read_csv(path)))
        elif exists and path.suffix == ".json":
            with open(path, "r", encoding="utf-8") as f:
                row_count = len(json.load(f))
        rows.append(
            {
                "Artifact": name,
                "RelativePath": str(path.relative_to(project_root)),
                "Exists": exists,
                "SizeKB": size_kb,
                "RecordOrKeyCount": row_count,
            }
        )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    # Không đặt ngưỡng viết cứng: chỉ tái tạo từ cấu hình đã chốt trong association_rules_meta.json
    if not DEFAULT_META_JSON.exists():
        raise FileNotFoundError(
            "Chưa tìm thấy models/association_rules_meta.json. "
            "Vui lòng chạy notebooks/04_association_rules.ipynb để chọn ngưỡng trên Validation trước."
        )
    with open(DEFAULT_META_JSON, "r", encoding="utf-8") as f:
        saved_meta = json.load(f)
    sb = saved_meta["split_boundaries"]
    hp = saved_meta["selected_hyperparameters"]
    rebuilt_meta = export_tv3_artifacts(
        val_start=sb["val_start"],
        test_start=sb["test_start"],
        min_support=hp["min_support"],
        min_confidence=hp["min_confidence"],
        min_lift=hp["min_lift"],
        max_len=hp["max_len"],
        ranking_strategy=hp["ranking_strategy"],
        top_n=saved_meta.get("top_n", 5),
        eval_n_values=saved_meta.get("evaluated_n_values", [3, 5, 10]),
        random_state=saved_meta.get("random_state", RANDOM_STATE),
        tuning_history=saved_meta.get("validation_tuning_history", []),
        ranking_strategy_history=saved_meta.get("validation_ranking_strategy_history", []),
        selection_rationale=hp.get("selection_rationale", ""),
    )
    print(json.dumps(rebuilt_meta["evaluation_metrics"], ensure_ascii=False, indent=2))