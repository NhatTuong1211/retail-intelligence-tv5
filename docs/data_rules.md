# DATA CLEANING RULES – ONLINE RETAIL

## 1. Mục đích

Tài liệu này quy định các nguyên tắc kiểm tra, làm sạch và chuẩn hóa bộ dữ liệu Online Retail trước khi thực hiện phân tích khám phá dữ liệu (EDA), phân tích doanh thu, hành vi mua hàng và phân khúc khách hàng.

Quy trình tiền xử lý được thực hiện bằng Python nhằm đảm bảo dữ liệu đầu ra có chất lượng, nhất quán và có khả năng tái lập. Đồng thời, dữ liệu được tổ chức thành hai bộ riêng biệt để đáp ứng nhu cầu phân tích của các thành viên trong nhóm.

## 2. Các quy tắc xử lý dữ liệu

| STT | Vấn đề | Quy tắc xử lý |
|---|---|---|
| 1 | Dữ liệu trùng lặp | Kiểm tra và loại bỏ các dòng dữ liệu trùng lặp hoàn toàn. |
| 2 | Hóa đơn bị hủy | Loại bỏ các giao dịch có InvoiceNo bắt đầu bằng ký tự C. |
| 3 | InvoiceNo bị thiếu | Loại bỏ các dòng không có mã hóa đơn. |
| 4 | StockCode bị thiếu | Loại bỏ các dòng không có mã sản phẩm. |
| 5 | Mã sản phẩm không phải hàng hóa | Loại bỏ các mã dịch vụ, phí và giao dịch nội bộ không thuộc hoạt động bán sản phẩm, bao gồm POST, D, M, BANK CHARGES, AMAZONFEE, CRUK, S và DOT. |
| 6 | Quantity không hợp lệ | Loại bỏ các dòng có Quantity <= 0. |
| 7 | UnitPrice không hợp lệ | Loại bỏ các dòng có UnitPrice <= 0. |
| 8 | InvoiceDate | Chuyển đổi InvoiceDate sang kiểu dữ liệu datetime; loại bỏ các dòng có ngày giao dịch không hợp lệ. |
| 9 | CustomerID bị thiếu | Giữ lại trong bộ dữ liệu giao dịch tổng thể; chỉ loại bỏ khi tạo bộ dữ liệu phục vụ phân tích khách hàng. |
| 10 | Kiểu dữ liệu | Chuẩn hóa InvoiceNo, StockCode và CustomerID sang kiểu chuỗi để đảm bảo tính nhất quán của mã định danh. |
| 11 | Revenue | Tạo cột Revenue theo công thức Revenue = Quantity × UnitPrice. |

## 3. Nguyên tắc thực hiện

- Giữ nguyên dữ liệu gốc trong thư mục `data/raw`.
- Không chỉnh sửa trực tiếp file dữ liệu gốc.
- Thực hiện xử lý bằng Python thông qua module `src/preprocessing.py` để đảm bảo khả năng tái lập.
- Ghi nhận số lượng bản ghi trước và sau từng bước xử lý.
- Lưu dữ liệu sau tiền xử lý vào thư mục `data/processed`.
- Kiểm tra kiểu dữ liệu, giá trị thiếu, dữ liệu trùng lặp và các giá trị không hợp lệ sau khi xử lý.
- Không loại bỏ giao dịch hợp lệ chỉ vì thiếu thông tin định danh khách hàng khi thực hiện phân tích doanh thu.

## 4. Tổ chức dữ liệu sau tiền xử lý

Sau khi áp dụng các quy tắc làm sạch, dữ liệu được chia thành hai bộ dữ liệu:

### 4.1. Bộ dữ liệu giao dịch tổng thể

**Tên file:** `cleaned_retail.parquet`

- Chứa các giao dịch bán hàng hợp lệ sau khi làm sạch.
- Giữ lại các giao dịch có CustomerID bị thiếu.
- Có bổ sung cột Revenue.
- Sử dụng cho phân tích chất lượng dữ liệu, EDA, doanh thu theo thời gian, quốc gia và sản phẩm.

### 4.2. Bộ dữ liệu giao dịch có thông tin khách hàng

**Tên file:** `cleaned_customer_retail.parquet`

- Được tạo từ bộ dữ liệu giao dịch tổng thể.
- Chỉ giữ lại các giao dịch có CustomerID hợp lệ.
- Sử dụng cho phân tích RFM, phân khúc khách hàng và các phân tích yêu cầu định danh khách hàng.

## 5. Đầu ra và kiểm soát chất lượng

Các tệp dữ liệu sau tiền xử lý được lưu trong thư mục `data/processed`, bao gồm:

- `cleaned_retail.parquet`
- `cleaned_customer_retail.parquet`
- Các tệp CSV tương ứng phục vụ kiểm tra và trao đổi dữ liệu khi cần thiết.

Thông tin kiểm soát chất lượng và số lượng bản ghi bị loại bỏ qua từng bước được ghi nhận trong các bảng thống kê đầu ra.

Sau khi hoàn thành, dữ liệu cần được kiểm tra để đảm bảo:

- Không còn hóa đơn bị hủy.
- Không còn dòng trùng lặp hoàn toàn.
- Quantity và UnitPrice đều lớn hơn 0.
- InvoiceDate có kiểu dữ liệu datetime hợp lệ.
- Revenue được tính đúng theo công thức.
- CustomerID bị thiếu chỉ xuất hiện trong bộ dữ liệu giao dịch tổng thể, không xuất hiện trong bộ dữ liệu dành cho phân tích khách hàng.

## 6. Lưu ý

Các quy tắc trên được áp dụng thống nhất trong quy trình tiền xử lý dữ liệu của TV1. Các thành viên sử dụng dữ liệu cần lựa chọn đúng bộ dữ liệu theo mục đích phân tích.

Đặc biệt, không sử dụng `cleaned_customer_retail.parquet` thay thế cho `cleaned_retail.parquet` khi phân tích tổng doanh thu, vì việc loại bỏ các giao dịch thiếu CustomerID có thể làm thay đổi kết quả thống kê doanh thu.