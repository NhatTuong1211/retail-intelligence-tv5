"""
tests/test_app_integration.py
Kiểm thử tích hợp toàn hệ thống, xử lý thiếu artifact, pipeline.py và chạy thử các trang Streamlit (TV5).
"""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.config import PIPELINE_LOG_PATH, PROJECT_ROOT
from src.pipeline import inspect_artifacts, inspect_modules, run_pipeline


def test_inspect_artifacts_handles_missing_file_without_crashing(tmp_path: Path):
    fake_specs = [
        {
            "owner": "TV5",
            "name": "missing_artifact.parquet",
            "kind": "Parquet",
            "paths": [tmp_path / "missing_artifact.parquet"],
            "description": "Tệp giả lập bị thiếu",
        }
    ]
    report_df = inspect_artifacts(fake_specs)
    assert len(report_df) == 1
    assert bool(report_df.iloc[0]["Hợp lệ"]) is False
    assert "Thiếu tệp" in report_df.iloc[0]["Trạng thái"]


def test_all_project_artifacts_and_modules_are_healthy():
    artifacts_df = inspect_artifacts()
    modules_df = inspect_modules()

    invalid_artifacts = artifacts_df[~artifacts_df["Hợp lệ"]]["Tên tệp"].tolist()
    invalid_modules = modules_df[~modules_df["Hợp lệ"]]["Module"].tolist()

    assert not invalid_artifacts, f"Các artifact bị thiếu hoặc lỗi: {invalid_artifacts}"
    assert not invalid_modules, f"Các module bị lỗi import: {invalid_modules}"


def test_pipeline_verify_mode_runs_and_writes_log():
    report = run_pipeline(rebuild_from_raw=False)
    assert report["success"] is True
    assert report["artifacts_valid"] == report["artifacts_total"]
    assert report["modules_valid"] == report["modules_total"]
    assert PIPELINE_LOG_PATH.exists()
    assert "HOÀN TẤT PIPELINE THÀNH CÔNG" in PIPELINE_LOG_PATH.read_text(encoding="utf-8")


def test_streamlit_app_and_page5_smoke_render():
    app_test = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=45)
    app_test.run(timeout=45)
    assert not app_test.exception, f"app.py phát sinh lỗi: {app_test.exception}"

    page5_test = AppTest.from_file(
        str(PROJECT_ROOT / "pages" / "5_Danh_gia_he_thong.py"), default_timeout=45
    )
    page5_test.run(timeout=45)
    assert not page5_test.exception, f"Trang 5 phát sinh lỗi: {page5_test.exception}"
