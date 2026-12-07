"""
main.py
Điểm vào tương thích ngược: ủy quyền trực tiếp cho app.py (5 trang chuẩn).
"""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / "app.py"), run_name="__main__")
