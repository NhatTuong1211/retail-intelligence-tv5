# Retail Intelligence System

Hệ thống phân khúc khách hàng và gợi ý sản phẩm bán kèm dựa trên dữ liệu giao dịch bán lẻ trực tuyến **UCI Online Retail** bằng Python, Scikit-learn, MLxtend và Streamlit.

## Bản tích hợp TV5 · Mức 2

Chạy từ thư mục gốc bằng `python -m streamlit run app.py`. Dùng môi trường riêng với Python 3.14 và các phiên bản trong `requirements.txt`. Không cần chạy pipeline trước khi mở dashboard nếu đã có dữ liệu và mô hình bàn giao.

Giao diện mới nằm trong `views/`, dùng `components/` và `services/store.py`. Các trang trong `pages/` là bản bàn giao ban đầu. Xem [đối chiếu phân công và nghiệm thu](báo%20cáo/phân%20công.md) để biết cách kiểm tra 16 tab. Bản chạy độc lập không kèm Excel gốc. Dashboard dùng dữ liệu lịch sử và các phiên độc lập.

## 1. Mục tiêu và 4 câu hỏi nghiên cứu

- **RQ1 (TV1) – Phân tích doanh thu và hành vi mua hàng:** Làm sạch dữ liệu chuẩn hóa, phân tích xu hướng doanh thu theo thời gian/quốc gia/sản phẩm và đánh giá mức độ tập trung doanh thu theo nguyên tắc Pareto.
- **RQ2 (TV2) – Phân khúc khách hàng RFM & K-Means:** Tính chỉ số Recency, Frequency, Monetary với ngày tham chiếu cố định (`2011-12-10`), biến đổi `log1p` + `StandardScaler`, lựa chọn `K = 3` qua Elbow/Silhouette và đối chiếu với phương pháp RFM Quantile.
- **RQ3 (TV3) – Luật kết hợp & Hệ thống gợi ý sản phẩm:** Chia dữ liệu giỏ hàng theo trục thời gian (`Train` -> `Validation` -> `Test`), khai phá luật kết hợp bằng FP-Growth và đánh giá khách quan `Hit Rate@N` đối chiếu với mô hình cơ sở (Baseline bán chạy nhất).
- **RQ4 (TV4) – Chiến lược kinh doanh, Hồ sơ 360° & Kế hoạch chiến dịch:** Xây dựng chiến lược chăm sóc có căn cứ cho từng cụm khách hàng, tách biệt giỏ hàng đại diện của phân khúc với hóa đơn thực tế gần nhất trong Hồ sơ khách hàng 360°, lọc danh sách khách hàng ưu tiên và xuất kế hoạch chiến dịch CSV (`UTF-8-SIG`).
- **Tích hợp Hệ thống & Đánh giá (TV5):** Kiến trúc điều hướng 5 trang Streamlit, cầu nối tra cứu xuyên trang, Trang 5 giám sát sức khỏe artifact & thông số tái lập, pipeline thực thi tự động (`src/pipeline.py`) và bộ kiểm thử tự động (`tests/`).

## 2. Cấu trúc thư mục dự án

```text
Retail_Intelligence/
├── app.py                              # Ứng dụng Streamlit chính điều hướng 5 trang (TV5)
├── pages/
│   ├── 1_Tong_quan.py                  # Trang 1: Tổng quan doanh thu & Pareto (TV1)
│   ├── 2_Phan_khuc_khach_hang.py       # Trang 2: Phân khúc RFM & K-Means (TV2)
│   ├── 3_Goi_y_san_pham.py             # Trang 3: Gợi ý sản phẩm & Kiểm thử hóa đơn Test (TV3)
│   ├── 4_Chien_luoc_kinh_doanh.py      # Trang 4: Chiến lược phân khúc, Hồ sơ 360° & CSV (TV4)
│   └── 5_Danh_gia_he_thong.py          # Trang 5: Đánh giá hệ thống & Thông tin tái lập (TV5)
├── src/
│   ├── config.py                       # Đường dẫn tương đối, hằng số và danh mục artifact (TV5)
│   ├── preprocessing.py                # Tiền xử lý dữ liệu và tạo biến Revenue (TV1)
│   ├── analytics.py                    # Thống kê KPI, doanh thu và Pareto (TV1)
│   ├── segmentation.py                 # Nạp scaler/K-Means và gán nhãn phân khúc (TV2)
│   ├── recommendation.py               # FP-Growth, gợi ý sản phẩm và Hit Rate@N (TV3)
│   ├── business_strategy.py            # Chiến lược phân khúc, Hồ sơ 360° và xuất CSV (TV4)
│   └── pipeline.py                     # Điều phối toàn bộ quy trình và ghi log hệ thống (TV5)
├── data/
│   ├── raw/Online Retail.xlsx          # Dữ liệu gốc UCI Online Retail
│   └── processed/                      # Tệp Parquet và CSV sạch dùng chung
├── models/                             # rfm_scaler.pkl, kmeans_model.pkl, metadata JSON
├── notebooks/                          # 01_data_quality -> 05_business_strategy
├── outputs/                            # Biểu đồ báo cáo (figures/), bảng (tables/) & pipeline.log
├── tests/                              # 5 tệp kiểm thử đơn vị và kiểm thử tích hợp (pytest)
└── docs/                               # Từ điển dữ liệu, quy tắc làm sạch, thiết kế & hướng dẫn
```

## 3. Hướng dẫn cài đặt và khởi chạy nhanh

### Bước 1: Tạo môi trường ảo và cài đặt thư viện

```bash
cd Retail_Intelligence
python3 -m venv .venv
source .venv/bin/activate        # Trên Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Bước 2: Kiểm tra sức khỏe hệ thống hoặc chạy Pipeline

```bash
# Kiểm tra nhanh toàn bộ dữ liệu sạch, mô hình và liên kết module hiện có:
python -m src.pipeline --verify-only

# Chế độ xử lý cần Excel gốc và các bảng, mô hình đã bàn giao của nhóm:
python -m src.pipeline
```

Nhật ký thực thi chi tiết được lưu tự động tại `outputs/pipeline.log`.

### Bước 3: Chạy bộ kiểm thử tự động (Unit & Integration Tests)

```bash
python -m pytest tests/ -v
```

### Bước 4: Khởi chạy ứng dụng Streamlit (5 trang)

```bash
streamlit run app.py
```

Xem chi tiết hướng dẫn thao tác từng trang và kịch bản thuyết trình demo tại `docs/user_guide.md`.
