# Retail Intelligence System — Hệ thống Phân tích Khách hàng & Gợi ý Sản phẩm Bán lẻ

Hệ thống phân tích doanh thu, phân khúc khách hàng RFM + K-Means, gợi ý sản phẩm bán kèm bằng FP-Growth và lập kế hoạch chiến dịch CRM trên dữ liệu giao dịch bán lẻ trực tuyến **UCI Online Retail**, triển khai thành ứng dụng Web đa trang bằng **Python, Scikit-learn, MLxtend, Streamlit và Pytest**.

## Bản tích hợp TV5 · Mức 2

Chạy từ thư mục gốc bằng `python -m streamlit run app.py`. Dùng môi trường riêng với Python 3.10+ (đã kiểm thử đến Python 3.14) và các phiên bản trong `requirements.txt`. Không cần chạy pipeline trước khi mở dashboard nếu đã có dữ liệu và mô hình bàn giao.

Năm trang chính thức nằm trong `pages/`, dùng `components/` và `services/store.py`. Xem [đối chiếu phân công và nghiệm thu](báo%20cáo/phân%20công.md) để biết cách kiểm tra 16 tab. Bản chạy độc lập không kèm Excel gốc. Dashboard dùng dữ liệu lịch sử và các phiên độc lập.

## 1. Mục tiêu, Phân công nhóm và 4 Câu hỏi nghiên cứu

- **RQ1 (TV1) – Phân tích doanh thu và hành vi mua hàng:** Làm sạch dữ liệu chuẩn hóa, tách hai tập giao dịch (toàn bộ đơn bán hợp lệ để tính đúng doanh thu và tập có `CustomerID` để phân tích hành vi khách hàng), phân tích xu hướng doanh thu theo thời gian/quốc gia/sản phẩm và đánh giá mức độ tập trung doanh thu theo nguyên tắc Pareto.
- **RQ2 (TV2) – Phân khúc khách hàng RFM & K-Means:** Tính chỉ số Recency, Frequency, Monetary với ngày tham chiếu cố định (`2011-12-10`), biến đổi `log1p` + `StandardScaler`, lựa chọn `K = 3` qua Elbow/Silhouette và đối chiếu với phương pháp RFM Quantile.
- **RQ3 (TV3) – Luật kết hợp & Hệ thống gợi ý sản phẩm:** Chia dữ liệu giỏ hàng theo trục thời gian (`Train` -> `Validation` -> `Test`), khai phá luật kết hợp bằng FP-Growth và đánh giá khách quan `Hit Rate@N` đối chiếu với mô hình cơ sở (Baseline bán chạy nhất).
- **RQ4 (TV4) – Chiến lược kinh doanh, Hồ sơ khách hàng & Kế hoạch chiến dịch:** Xây dựng chiến lược chăm sóc có căn cứ cho từng cụm khách hàng, tách biệt giỏ hàng đại diện của phân khúc với hóa đơn thực tế gần nhất trong Hồ sơ khách hàng, lọc danh sách khách hàng ưu tiên và xuất kế hoạch chiến dịch CSV (`UTF-8-SIG`).
- **Tích hợp Hệ thống & Đánh giá (TV5):** Kiến trúc điều hướng 5 trang Streamlit, cầu nối tra cứu xuyên trang, Trang 5 giám sát sức khỏe artifact & thông số tái lập, pipeline thực thi tự động (`src/pipeline.py`) và bộ kiểm thử tự động (`tests/`).

### Chi tiết phần đóng góp của Nguyễn Châu Nhật Tường (TV5 — Kiến trúc tích hợp 5 trang, Tầng dữ liệu & Kiểm thử tự động)
- **Kiến trúc ứng dụng 5 trang / 16 tab & Điều hướng xuyên trang (`app.py`, `pages/*.py`, `components/`):** Hợp nhất kết quả nghiên cứu của cả nhóm thành một nền tảng giao diện thống nhất; xây dựng luồng truyền trạng thái theo phiên (`st.session_state`) cho phép chuyển trực tiếp mã `CustomerID` đang tra cứu từ Trang 2 sang Hồ sơ khách hàng ở Trang 4, hoặc chuyển giỏ hàng đại diện từ Trang 4 sang bộ mô phỏng gợi ý FP-Growth ở Trang 3.
- **Tầng nạp dữ liệu an toàn & Bộ nhớ đệm theo thời điểm tệp (`services/store.py`):** Đọc Parquet/CSV/JSON với khóa cache gắn trực tiếp thời gian cập nhật tệp (`mtime`) và kiểm tra ràng buộc khóa ngoại `validate="many_to_one"` khi ghép nhãn phân khúc vào lịch sử giao dịch, ngăn lỗi nhân bản dòng ngầm.
- **Giám sát khả năng tái lập & Kiểm thử hồi quy (`pages/5_Danh_gia_he_thong.py`, `src/pipeline.py`, `tests/`):** Xây dựng Trang 5 kiểm tra trạng thái 23 artifacts và 7 module cốt lõi; mở rộng bộ kiểm thử tự động đạt **`26/26` ca kiểm thử (`pytest`)** bao phủ cả logic thuật toán lẫn kiểm thử dựng giao diện cho cả 5 trang (`tests/test_tv5_platform.py`).

## 2. Kết quả định lượng nổi bật & Minh họa trực quan

- **Quy mô dữ liệu sau làm sạch:** **`522.713` dòng giao dịch bán hàng hợp lệ** thuộc **`19.777` hóa đơn** và **`3.915` mã sản phẩm**, tương ứng **`£10.266.018`** doanh thu gộp; tách riêng **`4.334` khách hàng định danh** phục vụ mô hình hóa CRM.
- **Phân khúc khách hàng (`RFM + K-Means, K = 3`):** Tách bạch rõ 3 nhóm hành vi (*Khách hàng giá trị cao*, *Khách hàng tiềm năng*, *Khách hàng ít hoạt động*) và kết nối trực tiếp thành danh sách chiến dịch chăm sóc ưu tiên xuất file CSV chuẩn `UTF-8-SIG` (có dấu BOM mở đúng tiếng Việt trên Excel).
- **Hiệu quả hệ gợi ý bán kèm (`FP-Growth` trên tập Test theo thời gian):** Khi ẩn 1 sản phẩm trên **`3.325` hóa đơn kiểm thử độc lập**, mô hình luật kết hợp gợi ý trúng **`488` hóa đơn ở `Top-5` (`Hit Rate@5 = 14,68%`)**, cao gấp **gần 7 lần** so với mô hình cơ sở gợi ý mặt hàng bán chạy nhất (chỉ trúng **`70` hóa đơn**, `2,11%`).
- **Độ tin cậy phần mềm:** Vượt qua **`26/26` bài kiểm thử đơn vị và tích hợp** (`pytest`).

| Phân tích tập trung doanh thu theo quy luật Pareto (`TV1`) | Hồ sơ đặc trưng RFM của 3 phân khúc khách hàng (`TV2`) |
| :---: | :---: |
| ![Product Pareto](outputs/figures/product_pareto.png) | ![Cluster RFM Profile](outputs/figures/cluster_rfm_profile.png) |

## 3. Cấu trúc thư mục dự án

```text
Retail_Intelligence/
├── app.py                              # Ứng dụng Streamlit chính điều hướng 5 trang (TV5)
├── components/                         # Thẻ KPI, bảng biểu, CSS giao diện dùng chung (TV5)
├── services/
│   └── store.py                        # Đọc Parquet/CSV/JSON, ghép phân khúc & quản lý cache (TV5)
├── pages/
│   ├── 1_Tong_quan.py                  # Trang 1: Tổng quan doanh thu & Pareto (TV1)
│   ├── 2_Phan_khuc_khach_hang.py       # Trang 2: Phân khúc RFM & K-Means (TV2)
│   ├── 3_Goi_y_san_pham.py             # Trang 3: Gợi ý sản phẩm & Kiểm thử hóa đơn Test (TV3)
│   ├── 4_Chien_luoc_kinh_doanh.py      # Trang 4: Chiến lược phân khúc, Hồ sơ khách hàng & CSV (TV4)
│   └── 5_Danh_gia_he_thong.py          # Trang 5: Đánh giá hệ thống & Thông tin tái lập (TV5)
├── src/
│   ├── config.py                       # Đường dẫn tương đối, hằng số và danh mục artifact (TV5)
│   ├── preprocessing.py                # Tiền xử lý dữ liệu và tạo biến Revenue (TV1)
│   ├── analytics.py                    # Thống kê KPI, doanh thu và Pareto (TV1)
│   ├── segmentation.py                 # Nạp scaler/K-Means và gán nhãn phân khúc (TV2)
│   ├── recommendation.py               # FP-Growth, gợi ý sản phẩm và Hit Rate@N (TV3)
│   ├── business_strategy.py            # Chiến lược phân khúc, Hồ sơ khách hàng và xuất CSV (TV4)
│   └── pipeline.py                     # Điều phối toàn bộ quy trình và ghi log hệ thống (TV5)
├── data/
│   ├── raw/Online Retail.xlsx          # Dữ liệu gốc UCI Online Retail
│   └── processed/                      # Tệp Parquet và CSV sạch dùng chung
├── models/                             # rfm_scaler.pkl, kmeans_model.pkl, metadata JSON
├── notebooks/                          # 01_data_quality -> 05_business_strategy
├── outputs/                            # Biểu đồ báo cáo (figures/), bảng (tables/) & pipeline.log
├── tests/                              # 6 tệp kiểm thử đơn vị và kiểm thử tích hợp (26/26 pytest)
└── docs/                               # Từ điển dữ liệu, quy tắc làm sạch, thiết kế & hướng dẫn
```

## 4. Hướng dẫn cài đặt và khởi chạy nhanh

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
