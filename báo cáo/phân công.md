# Retail Intelligence — Phân công gốc và phần TV5 bổ sung

**Ngày đối chiếu 07/12/2026 · Bản giao diện Mức 2 · Người thực hiện phần bổ sung: TV5**

## 1. Phạm vi và kết quả

TV5 đã tích hợp 5 trang, 16 tab chính vào `app.py`, dùng lại dữ liệu và mô hình đã bàn giao. Bản này chạy được trên máy cá nhân. Mỗi phiên trình duyệt có bộ lọc và trạng thái tra cứu riêng. Chưa có URL Internet, danh sách người được mời hoặc hệ thống ghi trạng thái chăm sóc dùng chung.

Căn cứ đối chiếu là tài liệu **PHÂN CÔNG CÔNG VIỆC VÀ THỐNG NHẤT TRIỂN KHAI ĐỒ ÁN (Đã định dạng).docx** trong thư mục Final_project, đặc biệt các mục 2.1–2.5, 3.3, 5 và 6. Bảng dưới phân biệt người chịu trách nhiệm kết quả nghiên cứu với người thực hiện phần giao diện bổ sung.

## 2. Đối chiếu trách nhiệm

| Thành viên | Sản phẩm theo phân công gốc | Phần TV5 đã bổ sung trên bản tích hợp | Việc mới giao cho thành viên |
|---|---|---|---|
| TV1 · RQ1 | Làm sạch, hai bộ Parquet, thống kê chất lượng, doanh thu và Pareto, Trang 1 | Chia ba tab, đồng bộ bộ lọc ngày, nước, mã hàng, bổ sung giá trị đơn trung bình và ghi chú tháng chưa đủ dữ liệu | Không |
| TV2 · RQ2 | RFM, K-Means, so sánh phân vị, Elbow, Silhouette và tra cứu, Trang 2 | So sánh quy mô với doanh thu, gắn màu theo tên nhóm, tách tab nghiên cứu, chuyển thẳng khách đang xem sang Trang 4 | Không |
| TV3 · RQ3 | FP-Growth, giỏ hàng, luật, Baseline, đánh giá theo thời gian, thử hóa đơn, Trang 3 | Đặt giỏ cạnh kết quả, thể hiện Confidence bằng thanh tỷ lệ, nhận giỏ từ Trang 4, tách thử nghiệm hóa đơn và đối chiếu Baseline | Không |
| TV4 · RQ4 | Chiến lược, giỏ đại diện, hồ sơ 360°, chăm sóc ưu tiên và CSV, Trang 4 | Chia ba tab, hiển thị bộ lọc theo ngữ cảnh, nhận CustomerID, chuyển giỏ đại diện sang Trang 3, xuất CSV theo cả phân khúc và mức ưu tiên | Không |
| TV5 · Tích hợp | Điều hướng, Trang 5, cấu hình, pipeline, kiểm thử, hướng dẫn | Tạo lớp giao diện mới cho 5 trang, bộ đọc dữ liệu, cache, điều hướng liên trang, kiểm thử hồi quy và gói chạy độc lập | TV5 thực hiện toàn bộ phần bổ sung |

Các tệp Trang 1–5 trong `pages/` được giữ làm bản bàn giao. Điểm vào hiện dùng `views/` để tránh sửa các trang gốc. Đây là thay đổi về tổ chức giao diện so với đường dẫn quy định trong tài liệu. Khi nghiệm thu giao diện mới cần chạy `app.py`. Chạy trực tiếp trang cũ sẽ thấy bố cục cũ.

## 3. Bản đồ chức năng

| Trang và tệp tích hợp | Các tab chính | Cách kiểm tra |
|---|---|---|
| 1 · `views/overview.py` | Xu hướng · Sản phẩm & Pareto · Quốc gia | Chọn Germany, xem KPI thay đổi rồi đặt lại. Kiểm tra doanh thu gộp gồm cả hóa đơn thiếu mã khách. |
| 2 · `views/segmentation.py` | Tổng quan · RFM & phân vị · Đánh giá K-Means · Tra cứu khách hàng | Tra 12348, mở hồ sơ 360° và kiểm tra mã trên Trang 4. Tra 999999 để kiểm tra cảnh báo. |
| 3 · `views/recommendation.py` | Gợi ý theo giỏ hàng · Kiểm thử trên hóa đơn thật | Giỏ mở đầu dùng hai sản phẩm thật 22697 và 22699. Thay đổi giỏ hoặc Top-N. Bộ lọc trúng/trượt dùng N chuẩn trong metadata. Kết quả thử hóa đơn được tính theo N đang chọn. |
| 4 · `views/strategy.py` | Chiến lược phân khúc · Hồ sơ khách hàng 360° · Chiến dịch ưu tiên & xuất CSV | Thử giỏ đại diện tại Trang 3. Với một khách riêng, kiểm tra lịch sử mua và hóa đơn gần nhất ở hai mục khác nhau. Lọc rồi tải CSV UTF-8-SIG. |
| 5 · `views/evaluation.py` | Chất lượng dữ liệu · Phân cụm · Hệ gợi ý · Hệ thống & tái lập | Mở so sánh Top 3/5/10, xem các mốc thời gian, kiểm tra lại trạng thái tệp và module, thông số và nhật ký nếu có. |

**Cách đọc số liệu.** Trang 1 dùng toàn bộ giao dịch hợp lệ. Trang 2 và chiến lược phân khúc dùng giao dịch có CustomerID. Khi lọc phân khúc, tỷ trọng doanh thu vẫn lấy tổng doanh thu định danh làm mẫu số. Thẻ Hit Rate ở Trang 3 phản ánh tập Test đã đánh giá, không phải xác suất mua của giỏ hiện tại.

## 4. Thay đổi kỹ thuật của TV5

| Tệp | Vai trò |
|---|---|
| `app.py`, `.streamlit/config.toml` | Điểm vào, điều hướng, thanh bên, cấu hình hiển thị và tra cứu nhanh |
| `components/ui.py`, `components/platform.css` | Thẻ KPI, tiêu đề, bảng, biểu đồ, kiểu chữ, màu sắc, tab và đặt lại bộ lọc |
| `services/store.py` | Đọc CSV, Parquet, JSON, nối ClusterID vào giao dịch định danh, cache theo thời điểm cập nhật tệp |
| `views/*.py` | Bố cục mới gọi lại module và đọc kết quả bàn giao. Chỉ dựng nội dung tab chính đang mở. |
| `requirements.txt` | Cố định phiên bản đã thử nghiệm, gồm Streamlit 1.68.0 và scikit-learn 1.8.0 tương thích với mô hình đã lưu |
| `tests/test_tv5_platform.py` | Năm ca mở trang và một ca kiểm tra kết quả của bộ dữ liệu bàn giao |
| `README.md` | Chỉ dẫn chạy bản tích hợp và phân biệt với bản gốc |

Màu chung gồm xanh đậm `#243B53`, xanh nhấn `#6F97C2`, nền `#F4F6F9` và bề mặt `#FFFFFF`. Màu phân khúc gắn theo tên nghiệp vụ. Giá trị cao dùng `#6F97C2`, tiềm năng dùng `#D3AF6A`, ít hoạt động dùng `#C88C9C`. Màu đi kèm nhãn chữ để người xem không phải suy đoán.

## 5. Kết quả kiểm tra

- Môi trường sạch trên macOS dùng Python 3.14.6. Bộ kiểm thử đạt **26/26**, gồm 20 ca cũ và 6 ca TV5 mới. Kiểm thử chạy trên bản sao vì chế độ kiểm tra pipeline có ghi nhật ký.
- Đã đối chiếu nội dung 44 tệp tại `pages/*.py`, `src/*.py`, `data/processed/`, `models/` và `notebooks/` với mốc trước nâng cấp. Không phát hiện thay đổi.
- Đã mở 16 tab trên Chrome, kiểm tra chuyển hồ sơ 12348, cảnh báo mã không tồn tại, chuyển giỏ từ Trang 4 sang Trang 3, xóa giỏ và tải CSV. Bản CSV toàn bộ có 1.084 dòng khách hàng và dấu BOM UTF-8.
- Hai phiên trình duyệt độc lập đã được thử đồng thời. Phiên chọn Germany hiển thị 8.643 dòng giao dịch, phiên còn lại giữ nguyên dữ liệu toàn kỳ. Kiểm tra chiều rộng 390 px là mô phỏng trình duyệt, chưa phải thử trên thiết bị vật lý.
- Mốc đối chiếu của dữ liệu hiện tại gồm 522.713 dòng hợp lệ, 19.777 hóa đơn, 3.915 mã sản phẩm, 4.334 khách hàng, 3 cụm và £10.266.018,19 doanh thu gộp. Với 3.325 hóa đơn Test, mô hình trúng 488 và Baseline trúng 70 ở Top 5. Các mốc chỉ phục vụ kiểm thử, không dùng để gán kết quả lên giao diện.

## 6. Ranh giới nghiệm thu

- Không thay đổi thuật toán, ngưỡng nghiệp vụ, dữ liệu, mô hình hoặc pipeline. Không phát sinh yêu cầu chạy lại RFM, K-Means hay FP-Growth để dùng giao diện.
- Chưa bổ sung các hàm chuẩn còn thiếu trong module TV1 và TV2 theo mục 3.3. Pipeline vẫn cần một số bảng và mô hình có sẵn. Kết quả kiểm thử giao diện không chứng minh khả năng tạo lại toàn bộ kết quả từ Excel.
- 23 tệp và 7 module được kiểm tra theo danh mục của pipeline gốc. Chỉ số này phản ánh khả năng đọc tệp và nạp module, không thay thế kiểm tra tính đúng đắn của mô hình.
- Bản đóng gói phục vụ chạy web từ kết quả có sẵn, không có Excel gốc, hai CSV giao dịch trùng Parquet hay log máy cá nhân. Không tải dữ liệu lên dịch vụ ngoài. Chưa triển khai Internet và chưa cấp quyền người xem. Việc triển khai Community Cloud theo kế hoạch cần kết nối GitHub, ngoài phạm vi được phép lần này.
- Khi thay bộ dữ liệu, TV5 cần kiểm tra lại các mốc hồi quy, làm mới cache và thử lại các luồng liên trang. Các trạng thái trao đổi giữa người quản lý và cơ sở dữ liệu dùng chung thuộc Mức 3.
