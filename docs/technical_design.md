# Thiết Kế Kỹ Thuật Hệ Thống (Technical Design)

## 1. Kiến trúc phân tầng

Hệ thống **Retail Intelligence** tuân thủ kiến trúc tách biệt rõ ràng giữa **Tầng Dữ liệu & Mô hình (`data/`, `models/`)**, **Tầng Nghiệp vụ & Thuật toán (`src/`)** và **Tầng Trình diễn (`app.py`, `pages/`)**:

- **Tầng Trình diễn (`app.py` & `pages/1..5`):** Chỉ đảm nhiệm nhận bộ lọc từ người dùng, gọi hàm từ `src/`, nạp dữ liệu qua bộ nhớ đệm (`@st.cache_data` / `@st.cache_resource`) và hiển thị biểu đồ Plotly / bảng kết quả.
- **Tầng Nghiệp vụ (`src/`):**
  - `src/config.py`: Quản lý tập trung đường dẫn tương đối tính từ `PROJECT_ROOT`, hằng số `RANDOM_STATE = 42` và danh mục kiểm tra artifact.
  - `src/preprocessing.py` & `src/analytics.py` (TV1): Làm sạch giao dịch, tách hai luồng Parquet (`cleaned_retail.parquet` cho RQ1/RQ3 và `cleaned_customer_retail.parquet` cho RQ2/RQ4) và tính toán thống kê doanh thu/Pareto.
  - `src/segmentation.py` (TV2): Áp dụng biến đổi `np.log1p` và `StandardScaler` đã huấn luyện trước khi dự đoán cụm bằng `KMeans`.
  - `src/recommendation.py` (TV3): Biên dịch tập luật kết hợp FP-Growth sang cấu trúc tra cứu nhanh trong bộ nhớ, thực thi gợi ý sản phẩm theo chiến lược điểm tổng hợp (`composite`) và đối chiếu công bằng với Baseline bán chạy trên tập đánh giá cố định.
  - `src/business_strategy.py` (TV4): Kết nối phân khúc của TV2 với hàm `recommend_products()` của TV3 cho cả giỏ hàng đại diện phân khúc lẫn hóa đơn gần nhất của từng khách hàng.
  - `src/pipeline.py` (TV5): Điều phối thực thi tuần tự TV1 -> TV2 -> TV3 -> TV4, kiểm tra toàn vẹn đầu ra và ghi nhật ký `outputs/pipeline.log`.

## 2. Cơ chế đảm bảo tính nhất quán và tái lập

1. **Chuẩn hóa định danh:** `CustomerID` được chuẩn hóa về kiểu chuỗi không chứa hậu tố `.0`; `StockCode` được loại bỏ mã phí nội bộ và gộp biến thể chữ hoa/thường có cùng mô tả sản phẩm.
2. **Đọc động siêu dữ liệu:** Mốc ngày tham chiếu RFM (`reference_date = 2011-12-10`) được đọc từ `rfm_metadata.json`; mốc chia tập thời gian và bộ siêu tham số luật kết hợp được đọc từ `association_rules_meta.json`.
3. **Chịu lỗi an toàn (Graceful Degradation):** Các hàm tra cứu và kiểm tra trả về `None` hoặc `DataFrame` rỗng đúng cấu trúc cột khi không tìm thấy khách hàng, không có luật phù hợp hoặc thiếu tệp lẻ tẻ, giúp giao diện hiển thị cảnh báo thân thiện thay vì dừng đột ngột.
