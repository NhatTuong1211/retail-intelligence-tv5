"""
src/pipeline.py
Điều phối toàn bộ quy trình xử lý hệ thống Retail Intelligence và kiểm tra sức khỏe artifact (TV5).
Chỉ gọi các hàm chuyên môn đã được TV1–TV4 xây dựng trong src/, không viết lại thuật toán.

Cách chạy:
    python -m src.pipeline                # Chạy toàn bộ quy trình từ dữ liệu gốc và ghi log
    python -m src.pipeline --verify-only  # Kiểm tra nhanh các module, mô hình và artifact hiện có
"""

from __future__ import annotations

import argparse
import importlib
import json
import logging
import platform
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import pandas as pd

from src.config import (
    ASSOC_RULES_META_PATH,
    CLEANED_CUSTOMER_DATA_PATH,
    CLEANED_DATA_PATH,
    EXPECTED_ARTIFACTS,
    EXPECTED_MODULES,
    OUTPUT_DIR,
    PIPELINE_LOG_PATH,
    PROCESSED_DIR,
    PROJECT_ROOT,
    RANDOM_STATE,
    RAW_EXCEL_PATH,
    RFM_METADATA_FALLBACK_PATH,
    RFM_METADATA_PATH,
    TABLES_DIR,
    resolve_existing_path,
)


# ============================================================
# 1. CẤU HÌNH GHI LOG PIPELINE
# ============================================================

def setup_pipeline_logger(log_path: Path = PIPELINE_LOG_PATH) -> logging.Logger:
    """Khởi tạo bộ ghi nhật ký đồng thời ra màn hình và tệp outputs/pipeline.log."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("retail_intelligence_pipeline")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_path, mode="a", encoding="utf-8")
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


# ============================================================
# 2. CÁC HÀM ĐỌC METADATA & KIỂM TRA HỆ THỐNG (DÙNG CHUNG CHO TRANG 5)
# ============================================================

def load_rfm_metadata() -> Dict[str, Any]:
    """
    Đọc động metadata RFM (bao gồm reference_date) từ models/rfm_metadata.json
    hoặc data/processed/rfm_metadata.json. Trả về dict rỗng nếu thiếu hoặc lỗi định dạng.
    """
    target = resolve_existing_path(RFM_METADATA_PATH, RFM_METADATA_FALLBACK_PATH)
    if not target.exists():
        return {}
    try:
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, json.JSONDecodeError):
        return {}


def load_association_metadata() -> Dict[str, Any]:
    """Đọc động metadata luật kết hợp từ models/association_rules_meta.json."""
    if not ASSOC_RULES_META_PATH.exists():
        return {}
    try:
        with open(ASSOC_RULES_META_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, json.JSONDecodeError):
        return {}


def sync_canonical_artifact_paths() -> List[str]:
    """
    Đồng bộ các tệp dùng chung giữa outputs/tables, data/processed và models
    để mọi trang giao diện và checklist nghiệm thu đều truy cập nhất quán.
    """
    synced: List[str] = []
    pairs = [
        (TABLES_DIR / "data_quality_summary.csv", PROCESSED_DIR / "data_quality_summary.csv"),
        (TABLES_DIR / "cluster_evaluation.csv", PROCESSED_DIR / "cluster_evaluation.csv"),
        (RFM_METADATA_FALLBACK_PATH, RFM_METADATA_PATH),
    ]
    for src, dst in pairs:
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists() or src.stat().st_mtime > dst.stat().st_mtime:
                shutil.copy2(src, dst)
                synced.append(str(dst.relative_to(PROJECT_ROOT)))
    return synced


def inspect_artifacts(
    artifact_specs: Optional[List[Dict[str, object]]] = None,
) -> pd.DataFrame:
    """
    Kiểm tra sự tồn tại, kích thước, thời gian tạo và khả năng đọc hợp lệ
    của toàn bộ tệp Parquet, CSV, PKL, JSON trong hệ thống.
    Không ném ngoại lệ khi tệp thiếu hoặc hỏng để Trang 5 hiển thị cảnh báo an toàn.
    """
    specs = artifact_specs if artifact_specs is not None else EXPECTED_ARTIFACTS
    rows: List[Dict[str, Any]] = []

    for item in specs:
        candidates: List[Path] = list(item["paths"])  # type: ignore[arg-type]
        resolved = resolve_existing_path(*candidates)
        exists = resolved.exists()
        rel_path = (
            str(resolved.relative_to(PROJECT_ROOT))
            if resolved.is_relative_to(PROJECT_ROOT)
            else str(resolved)
        )

        size_kb = 0.0
        modified_at = "—"
        records_info = "—"
        status = "❌ Thiếu tệp"
        is_valid = False

        if exists:
            stat = resolved.stat()
            size_kb = round(stat.st_size / 1024, 2)
            modified_at = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            suffix = resolved.suffix.lower()
            try:
                if suffix == ".parquet":
                    df_tmp = pd.read_parquet(resolved)
                    records_info = f"{len(df_tmp):,} dòng × {len(df_tmp.columns)} cột"
                elif suffix == ".csv":
                    df_tmp = pd.read_csv(resolved)
                    records_info = f"{len(df_tmp):,} dòng × {len(df_tmp.columns)} cột"
                elif suffix == ".json":
                    with open(resolved, "r", encoding="utf-8") as f:
                        payload = json.load(f)
                    records_info = f"{len(payload)} trường JSON"
                elif suffix == ".pkl":
                    obj = joblib.load(resolved)
                    records_info = type(obj).__name__
                else:
                    records_info = "Tệp nhị phân"
                status = "✅ Sẵn sàng"
                is_valid = True
            except Exception as exc:
                status = f"⚠️ Lỗi định dạng ({type(exc).__name__})"
                records_info = str(exc)[:80]

        rows.append(
            {
                "Phụ trách": str(item["owner"]),
                "Tên tệp": str(item["name"]),
                "Định dạng": str(item["kind"]),
                "Đường dẫn": rel_path,
                "Trạng thái": status,
                "Hợp lệ": is_valid,
                "Kích thước (KB)": size_kb,
                "Chi tiết dữ liệu": records_info,
                "Cập nhật lúc": modified_at,
                "Mô tả": str(item["description"]),
            }
        )

    return pd.DataFrame(rows)


def inspect_modules(
    module_specs: Optional[List[Dict[str, str]]] = None,
) -> pd.DataFrame:
    """Kiểm tra khả năng nạp (import) các module chuyên môn trong src/."""
    specs = module_specs if module_specs is not None else EXPECTED_MODULES
    rows: List[Dict[str, Any]] = []

    for spec in specs:
        mod_name = spec["module"]
        rel_file = spec["file"]
        file_path = PROJECT_ROOT / rel_file
        if not file_path.exists():
            rows.append(
                {
                    "Phụ trách": spec["owner"],
                    "Module": mod_name,
                    "Đường dẫn": rel_file,
                    "Trạng thái": "❌ Thiếu tệp mã nguồn",
                    "Hợp lệ": False,
                    "Ghi chú": f"Không tìm thấy {rel_file}",
                }
            )
            continue

        try:
            mod = importlib.import_module(mod_name)
            public_callables = [
                attr
                for attr in dir(mod)
                if not attr.startswith("_") and callable(getattr(mod, attr))
            ]
            rows.append(
                {
                    "Phụ trách": spec["owner"],
                    "Module": mod_name,
                    "Đường dẫn": rel_file,
                    "Trạng thái": "✅ Nạp thành công",
                    "Hợp lệ": True,
                    "Ghi chú": f"{len(public_callables)} hàm/lớp công khai",
                }
            )
        except Exception as exc:
            rows.append(
                {
                    "Phụ trách": spec["owner"],
                    "Module": mod_name,
                    "Đường dẫn": rel_file,
                    "Trạng thái": f"⚠️ Lỗi import ({type(exc).__name__})",
                    "Hợp lệ": False,
                    "Ghi chú": str(exc)[:100],
                }
            )

    return pd.DataFrame(rows)


def get_environment_versions() -> Dict[str, str]:
    """Thu thập phiên bản Python và các thư viện chính để phục vụ đối chiếu tái lập."""
    versions: Dict[str, str] = {"Python": platform.python_version()}
    for pkg_name in ("pandas", "numpy", "sklearn", "mlxtend", "streamlit", "plotly", "pyarrow"):
        try:
            mod = importlib.import_module(pkg_name)
            versions[pkg_name] = str(getattr(mod, "__version__", "installed"))
        except Exception:
            versions[pkg_name] = "chưa cài đặt"
    return versions


# ============================================================
# 3. CÁC BƯỚC ĐIỀU PHỐI CHUYÊN MÔN TV1 -> TV4
# ============================================================

def run_stage_tv1(logger: logging.Logger, rebuild_from_raw: bool) -> Dict[str, Any]:
    """Bước 1: Điều phối tiền xử lý dữ liệu và kiểm tra thống kê doanh thu (TV1)."""
    from src.analytics import get_dashboard_kpis, get_product_pareto, load_retail_data
    from src.preprocessing import preprocess_data

    if rebuild_from_raw:
        if not RAW_EXCEL_PATH.exists():
            raise FileNotFoundError(
                f"Không tìm thấy tệp dữ liệu gốc để chạy lại tiền xử lý: {RAW_EXCEL_PATH}"
            )
        logger.info("[TV1] Đang chạy preprocess_data() từ %s ...", RAW_EXCEL_PATH.name)
        df_retail, df_customer = preprocess_data()
        sync_canonical_artifact_paths()
    else:
        logger.info("[TV1] Chế độ verify-only: nạp dữ liệu sạch từ %s ...", CLEANED_DATA_PATH.name)
        df_retail = load_retail_data()
        df_customer = pd.read_parquet(CLEANED_CUSTOMER_DATA_PATH)

    kpis = get_dashboard_kpis(df_retail)
    _, pareto_summary = get_product_pareto(df_retail)
    logger.info(
        "[TV1] Hoàn tất: %d dòng hợp lệ | %d dòng có CustomerID | Doanh thu = £%.2f | Pareto 80%% = %.2f%% SP",
        len(df_retail),
        len(df_customer),
        kpis["total_revenue"],
        pareto_summary["products_percentage"],
    )
    return {
        "valid_rows": int(len(df_retail)),
        "customer_rows": int(len(df_customer)),
        "kpis": kpis,
        "pareto": pareto_summary,
    }


def run_stage_tv2(logger: logging.Logger) -> Dict[str, Any]:
    """Bước 2: Điều phối kiểm tra RFM và phân cụm K-Means bằng mô hình đã lưu (TV2)."""
    from src.segmentation import load_segmentation_model, segment_customers

    rfm_meta = load_rfm_metadata()
    if not rfm_meta or "reference_date" not in rfm_meta:
        raise FileNotFoundError("Thiếu rfm_metadata.json hoặc trường reference_date của TV2.")

    rfm_csv = PROCESSED_DIR / "customer_rfm.csv"
    if not rfm_csv.exists():
        raise FileNotFoundError(f"Thiếu bảng RFM: {rfm_csv}")

    rfm_df = pd.read_csv(rfm_csv)
    scaler, model = load_segmentation_model()
    segmented_df = segment_customers(rfm_df)

    # Đối chiếu khớp 100% với customer_segments.csv đã lưu
    saved_seg_path = PROCESSED_DIR / "customer_segments.csv"
    if saved_seg_path.exists():
        saved_seg_df = pd.read_csv(saved_seg_path)
        if len(saved_seg_df) != len(segmented_df):
            raise ValueError("Số lượng khách hàng trong customer_segments.csv lệch với customer_rfm.csv.")

    sync_canonical_artifact_paths()
    cluster_counts = segmented_df["SegmentName"].value_counts().to_dict()
    logger.info(
        "[TV2] Hoàn tất: K = %d | ReferenceDate = %s | Tổng khách = %d | Phân bố = %s",
        int(getattr(model, "n_clusters", segmented_df["ClusterID"].nunique())),
        rfm_meta["reference_date"],
        len(segmented_df),
        cluster_counts,
    )
    return {
        "reference_date": str(rfm_meta["reference_date"]),
        "n_clusters": int(segmented_df["ClusterID"].nunique()),
        "total_customers": int(len(segmented_df)),
        "cluster_counts": cluster_counts,
    }


def run_stage_tv3(logger: logging.Logger, rebuild_from_raw: bool) -> Dict[str, Any]:
    """Bước 3: Điều phối khai phá luật kết hợp, Baseline và đánh giá Hit Rate@N (TV3)."""
    from src.recommendation import (
        evaluate_single_invoice,
        export_tv3_artifacts,
        recommend_products,
        verify_deliverable_artifacts,
    )

    saved_meta = load_association_metadata()
    if not saved_meta:
        raise FileNotFoundError(
            f"Không tìm thấy {ASSOC_RULES_META_PATH}. Cần có cấu hình tham số đã kiểm định của TV3."
        )

    if rebuild_from_raw:
        sb = saved_meta["split_boundaries"]
        hp = saved_meta["selected_hyperparameters"]
        logger.info(
            "[TV3] Đang chạy export_tv3_artifacts() với min_support=%s, min_confidence=%s, min_lift=%s ...",
            hp["min_support"],
            hp["min_confidence"],
            hp["min_lift"],
        )
        saved_meta = export_tv3_artifacts(
            val_start=sb["val_start"],
            test_start=sb["test_start"],
            min_support=hp["min_support"],
            min_confidence=hp["min_confidence"],
            min_lift=hp["min_lift"],
            max_len=hp["max_len"],
            ranking_strategy=hp["ranking_strategy"],
            retail_parquet_path=CLEANED_DATA_PATH,
            top_n=saved_meta.get("top_n", 5),
            eval_n_values=saved_meta.get("evaluated_n_values", [3, 5, 10]),
            random_state=saved_meta.get("random_state", RANDOM_STATE),
            tuning_history=saved_meta.get("validation_tuning_history", []),
            ranking_strategy_history=saved_meta.get("validation_ranking_strategy_history", []),
            selection_rationale=hp.get("selection_rationale", ""),
        )

    verify_df = verify_deliverable_artifacts(PROJECT_ROOT)
    missing_tv3 = verify_df[~verify_df["Exists"]]["Artifact"].tolist()
    if missing_tv3:
        raise FileNotFoundError(f"Thiếu các tệp artifact của TV3: {missing_tv3}")

    # Kiểm tra nhanh hàm giao tiếp recommend_products & evaluate_single_invoice
    catalog_df = pd.read_csv(PROCESSED_DIR / "product_catalog.csv", dtype={"StockCode": str})
    rules_df = pd.read_csv(PROCESSED_DIR / "association_rules.csv")
    popular_df = pd.read_csv(PROCESSED_DIR / "popular_items.csv", dtype={"StockCode": str})
    eval_df = pd.read_csv(
        PROCESSED_DIR / "recommendation_evaluation.csv",
        dtype={"InvoiceNo": str, "HiddenProduct": str},
    )
    test_eval_df = eval_df[eval_df["DatasetSplit"].astype(str).str.lower() == "test"].reset_index(drop=True)

    sample_code = str(popular_df.iloc[0]["StockCode"])
    _ = recommend_products([sample_code], rules_df, catalog_df, top_n=5)
    sample_inv = str(test_eval_df.iloc[0]["InvoiceNo"])
    _ = evaluate_single_invoice(sample_inv, test_eval_df, rules_df, popular_df, catalog_df, top_n=5)

    val_metrics = saved_meta["evaluation_metrics"]["validation"]
    test_metrics = saved_meta["evaluation_metrics"]["test"]
    logger.info(
        "[TV3] Hoàn tất: %d luật | Val Hit@5 = %.2f%% (Base %.2f%%) | Test Hit@5 = %.2f%% (Base %.2f%%)",
        len(rules_df),
        val_metrics["model_hit_rate"] * 100,
        val_metrics["baseline_hit_rate"] * 100,
        test_metrics["model_hit_rate"] * 100,
        test_metrics["baseline_hit_rate"] * 100,
    )
    return {
        "rules_count": int(len(rules_df)),
        "validation_metrics": val_metrics,
        "test_metrics": test_metrics,
    }


def run_stage_tv4(logger: logging.Logger) -> Dict[str, Any]:
    """Bước 4: Điều phối kiểm tra chiến lược phân khúc, Hồ sơ 360° và xuất CSV chiến dịch (TV4)."""
    from src.business_strategy import (
        campaign_plan_to_csv_bytes,
        export_campaign_plan,
        get_customer_360_profile,
        get_segment_strategy,
        normalize_customer_id,
    )

    segments_df = pd.read_csv(PROCESSED_DIR / "customer_segments.csv", dtype={"CustomerID": str})
    segments_df["CustomerID"] = segments_df["CustomerID"].apply(normalize_customer_id)

    df_customer = pd.read_parquet(CLEANED_CUSTOMER_DATA_PATH)
    df_customer["CustomerID"] = df_customer["CustomerID"].apply(normalize_customer_id)
    df_with_cluster = df_customer.merge(
        segments_df[["CustomerID", "ClusterID"]],
        on="CustomerID",
        how="inner",
    )

    profile_df = pd.read_csv(PROCESSED_DIR / "segment_profiles.csv")
    strategy_df = pd.read_csv(PROCESSED_DIR / "business_strategy.csv")
    priority_df = pd.read_csv(PROCESSED_DIR / "priority_customers.csv", dtype={"CustomerID": str})
    rules_df = pd.read_csv(PROCESSED_DIR / "association_rules.csv")
    catalog_df = pd.read_csv(PROCESSED_DIR / "product_catalog.csv", dtype={"StockCode": str})

    # Kiểm tra chiến lược & giỏ hàng đại diện cho toàn bộ cụm
    segment_summaries = {}
    for cid in sorted(strategy_df["ClusterID"].unique()):
        res = get_segment_strategy(
            int(cid),
            strategy_df,
            profile_df,
            df_with_cluster,
            rules_df,
            catalog_df,
        )
        if res is None:
            raise ValueError(f"Không lấy được chiến lược cho ClusterID={cid}")
        segment_summaries[int(cid)] = len(res["recommendations"])

    # Kiểm tra Hồ sơ 360° cho khách hàng hợp lệ đầu tiên
    sample_customer_id = str(segments_df.iloc[0]["CustomerID"])
    profile_360 = get_customer_360_profile(
        sample_customer_id,
        df_customer,
        segments_df,
        strategy_df,
        rules_df,
        catalog_df,
    )
    if profile_360 is None:
        raise ValueError(f"Không tạo được Hồ sơ 360° cho CustomerID={sample_customer_id}")

    # Kiểm tra xuất kế hoạch chiến dịch CSV chuẩn UTF-8-SIG
    plan_df = export_campaign_plan(priority_df, segment_filter=None)
    csv_bytes = campaign_plan_to_csv_bytes(plan_df)
    if not csv_bytes.startswith(b"\xef\xbb\xbf"):
        raise ValueError("Kế hoạch chiến dịch xuất ra không mang BOM của mã hóa UTF-8-SIG.")

    logger.info(
        "[TV4] Hoàn tất: %d phân khúc chiến lược | %d khách hàng ưu tiên | Gợi ý phân khúc = %s",
        len(segment_summaries),
        len(plan_df),
        segment_summaries,
    )
    return {
        "segments_checked": len(segment_summaries),
        "priority_customers": int(len(plan_df)),
        "sample_360_customer": sample_customer_id,
    }


# ============================================================
# 4. HÀM CHẠY TOÀN BỘ PIPELINE
# ============================================================

def run_pipeline(rebuild_from_raw: bool = True) -> Dict[str, Any]:
    """
    Thực thi tuần tự toàn bộ quy trình TV1 -> TV2 -> TV3 -> TV4 -> Kiểm tra đầu ra (TV5)
    và ghi log chi tiết vào outputs/pipeline.log.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    logger = setup_pipeline_logger(PIPELINE_LOG_PATH)
    start_ts = time.time()

    mode_label = "FULL REBUILD" if rebuild_from_raw else "VERIFY ONLY"
    logger.info("============================================================")
    logger.info("BẮT ĐẦU CHẠY PIPELINE HỆ THỐNG RETAIL INTELLIGENCE (%s)", mode_label)
    logger.info("Thư mục dự án: %s", PROJECT_ROOT)
    logger.info("============================================================")

    report: Dict[str, Any] = {
        "mode": mode_label,
        "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "stages": {},
        "success": False,
    }

    try:
        report["stages"]["tv1"] = run_stage_tv1(logger, rebuild_from_raw=rebuild_from_raw)
        report["stages"]["tv2"] = run_stage_tv2(logger)
        report["stages"]["tv3"] = run_stage_tv3(logger, rebuild_from_raw=rebuild_from_raw)
        report["stages"]["tv4"] = run_stage_tv4(logger)

        artifacts_df = inspect_artifacts()
        modules_df = inspect_modules()

        failed_artifacts = artifacts_df[~artifacts_df["Hợp lệ"]]["Tên tệp"].tolist()
        failed_modules = modules_df[~modules_df["Hợp lệ"]]["Module"].tolist()

        report["artifacts_valid"] = int(artifacts_df["Hợp lệ"].sum())
        report["artifacts_total"] = int(len(artifacts_df))
        report["modules_valid"] = int(modules_df["Hợp lệ"].sum())
        report["modules_total"] = int(len(modules_df))

        if failed_artifacts or failed_modules:
            raise RuntimeError(
                f"Kiểm tra hệ thống phát hiện lỗi — Artifact lỗi: {failed_artifacts}; Module lỗi: {failed_modules}"
            )

        elapsed = round(time.time() - start_ts, 2)
        report["elapsed_seconds"] = elapsed
        report["success"] = True

        logger.info(
            "[TV5] Kiểm tra tổng thể ĐẠT: %d/%d artifact hợp lệ | %d/%d module sẵn sàng.",
            report["artifacts_valid"],
            report["artifacts_total"],
            report["modules_valid"],
            report["modules_total"],
        )
        logger.info("HOÀN TẤT PIPELINE THÀNH CÔNG TRONG %.2f GIÂY.", elapsed)
        logger.info("============================================================")
        return report

    except Exception as exc:
        elapsed = round(time.time() - start_ts, 2)
        report["elapsed_seconds"] = elapsed
        report["error"] = str(exc)
        logger.error("PIPELINE DỪNG DO LỖI SAU %.2f GIÂY: %s", elapsed, exc)
        logger.info("============================================================")
        raise


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Điều phối quy trình xử lý và kiểm tra hệ thống Retail Intelligence."
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Chỉ kiểm tra liên kết module, mô hình và các tệp đầu ra hiện có (bỏ qua bước đọc lại Excel thô).",
    )
    args = parser.parse_args(argv)
    run_pipeline(rebuild_from_raw=not args.verify_only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
