# Hướng Dẫn Cài Đặt, Sử Dụng Ứng Dụng & Kịch Bản Demo Bảo Vệ

## 1. Yêu cầu hệ thống và cài đặt

1. **Phiên bản Python:** Khuyến nghị Python `3.10+`.
2. **Đặt tệp dữ liệu gốc** (nếu cần chạy lại từ đầu): `data/raw/Online Retail.xlsx`.
3. **Cài đặt thư viện trong môi trường ảo:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. **Khởi động ứng dụng:**
   ```bash
   streamlit run app.py
   ```

---

## 2. Hướng dẫn sử dụng 5 trang chức năng

### Trang 1 – Tổng quan doanh thu (`pages/1_Tong_quan.py`)
- **Bộ lọc thanh bên:** Chọn khoảng ngày giao dịch, lọc một hoặc nhiều quốc gia, hoặc lọc theo mã sản phẩm `StockCode`.
- **Nội dung chính:** 4 thẻ KPI tổng quan, biểu đồ doanh thu theo tháng, ngày trong tuần, khung giờ trong ngày, Top 10 sản phẩm, phân tích Pareto (xác định tỷ lệ sản phẩm tạo ra 80% doanh thu) và Top quốc gia.

### Trang 2 – Phân khúc khách hàng (`pages/2_Phan_khuc_khach_hang.py`)
- **Bộ lọc thanh bên:** Lọc theo tên phân khúc (`Khách hàng giá trị cao`, `Khách hàng tiềm năng`, `Khách hàng ít hoạt động`).
- **Nội dung chính:** Quy mô và tỷ trọng từng cụm, bảng trung bình/trung vị RFM, đường cong Elbow & Silhouette Score giải thích lý do chọn `K = 3`, bảng chéo đối chiếu K-Means với RFM Quantile và ô **Tra cứu thông tin khách hàng** theo `CustomerID`.
- **Chuyển nhanh sang Hồ sơ 360°:** Mở mục **🔗 Tra cứu nhanh Hồ sơ 360° (Trang 4)** ở cuối thanh bên, nhập `CustomerID` vừa xem (ví dụ `12347`) và nhấn **Mở Hồ sơ 360° tại Trang 4**.

### Trang 3 – Gợi ý sản phẩm (`pages/3_Goi_y_san_pham.py`)
- **Tab Tính năng A (Gợi ý theo giỏ hàng):** Tìm và chọn một hoặc nhiều sản phẩm theo tên mô tả (`DisplayLabel`), điều chỉnh thanh trượt `Top-N` để xem danh sách sản phẩm mua kèm kèm chỉ số `Support`, `Confidence`, `Lift` và mã kích hoạt.
- **Tab Tính năng B (Kiểm thử trên hóa đơn Test thật):** Lọc hóa đơn thuộc tập Test (tất cả / đoán trúng `ModelHit = 1` / đoán trượt `ModelHit = 0`), xem sản phẩm mục tiêu bị ẩn (`HiddenProduct`), giỏ hàng đầu vào (`ObservedBasket`) và đối chiếu trực diện kết quả Top-N của **Mô hình Luật kết hợp** so với **Baseline Bán chạy nhất**.

### Trang 4 – Chiến lược kinh doanh (`pages/4_Chien_luoc_kinh_doanh.py`)
- **Khối 1 – Chiến lược theo phân khúc:** Chọn phân khúc ở thanh bên để xem đặc điểm RFM, mục tiêu kinh doanh, hành động chăm sóc, **giỏ hàng đại diện Top-5** của phân khúc và gợi ý bán kèm tương ứng.
- **Khối 2 – Hồ sơ khách hàng 360°:** Nhập `CustomerID` (chấp nhận cả `12347` hoặc `12347.0`; báo cảnh báo rõ nếu mã không tồn tại) để xem 4 tab: *Sản phẩm thường mua*, *Hóa đơn gần nhất*, *Gợi ý cá nhân hóa* (chỉ tính trên hóa đơn gần nhất) và *Chiến lược chăm sóc*.
- **Khối 3 – Danh sách khách hàng ưu tiên & Xuất CSV:** Lọc theo phân khúc và mức ưu tiên, xem căn cứ chọn ngưỡng Recency và bấm **Tải kế hoạch chiến dịch (CSV)** (đã mã hóa `UTF-8-SIG` hiển thị chuẩn tiếng Việt trên Excel).

### Trang 5 – Đánh giá hệ thống (`pages/5_Danh_gia_he_thong.py`)
- Tổng hợp bảng chất lượng dữ liệu trước/sau làm sạch (TV1), kết quả đánh giá cụm (TV2), bảng & biểu đồ `Hit Rate@N` trên Validation/Test so với Baseline (TV3), bảng kiểm tra trực tiếp 23 tệp artifact & 7 module Python và bảng thông số tái lập (`reference_date`, `random_state`, phiên bản thư viện, nhật ký `outputs/pipeline.log`).

---

## 3. Kịch bản Demo 5 phút khi bảo vệ đồ án

1. **Phút 1 (Trang 1 – Bức tranh kinh doanh):** Trình bày quy mô £10.27M doanh thu trên 19,777 hóa đơn, chỉ ra đỉnh mùa vụ tháng 11/2011 và quy luật Pareto (**21.07%** mã sản phẩm mang lại **80%** doanh thu). Thử lọc nhanh `United Kingdom` hoặc `Germany` để chứng minh KPI & biểu đồ cập nhật động.
2. **Phút 2 (Trang 2 – Chân dung phân khúc):** Chỉ ra cơ sở chọn `K = 3` và sự phân hóa rõ rệt: nhóm **Khách hàng giá trị cao** chỉ chiếm **17.31%** số lượng nhưng đóng góp tới **67.88%** doanh thu. Tra cứu mẫu khách hàng `12347`, sau đó bấm nút chuyển nhanh ở thanh bên sang Trang 4.
3. **Phút 3 (Trang 3 – Kiểm chứng mô hình gợi ý):** Thử thêm sản phẩm bộ tách trà Regency vào giỏ ở Tab A để xem luật có Lift cao; chuyển sang Tab B chọn một hóa đơn Test có `ModelHit = 1` để chứng minh mô hình đoán trúng `HiddenProduct` trong khi Baseline bán chạy đoán trượt (`14.68%` vs `2.11%` tại Top-5).
4. **Phút 4 (Trang 4 – Từ phân tích sang hành động):** Trình diễn Hồ sơ 360° của khách `12347` (nhấn mạnh sự tách biệt giữa lịch sử mua và hóa đơn gần nhất), thử nhập mã sai `999999` để chứng minh xử lý lỗi an toàn, rồi bấm tải tệp `ke_hoach_chien_dich.csv`.
5. **Phút 5 (Trang 5 – Tính toàn vẹn & tái lập):** Mở Trang 5 xác nhận **23/23 artifact sẵn sàng**, **7/7 module hoạt động**, `reference_date = 2011-12-10`, `random_state = 42` và mở khung nhật ký `pipeline.log`.
