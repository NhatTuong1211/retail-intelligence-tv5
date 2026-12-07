# DATA DICTIONARY – ONLINE RETAIL

## 1. Giới thiệu dữ liệu

Bộ dữ liệu Online Retail được sử dụng để phân tích hoạt động mua bán của một cửa hàng bán lẻ trực tuyến. Mỗi bản ghi thể hiện một dòng sản phẩm thuộc một hóa đơn giao dịch, bao gồm thông tin về mã hóa đơn, sản phẩm, số lượng, đơn giá, thời gian giao dịch và khách hàng.

Dữ liệu sau tiền xử lý được sử dụng làm cơ sở cho các hoạt động phân tích doanh thu, hành vi mua hàng và phân khúc khách hàng.

## 2. Mô tả các trường dữ liệu

| Tên cột | Kiểu dữ liệu sau tiền xử lý | Ý nghĩa |
|---|---|---|
| InvoiceNo | String | Mã hóa đơn giao dịch |
| StockCode | String | Mã định danh sản phẩm |
| Description | Object | Mô tả tên sản phẩm |
| Quantity | Integer (int64) | Số lượng sản phẩm trong giao dịch |
| InvoiceDate | Datetime | Ngày và giờ lập hóa đơn |
| UnitPrice | Float (float64) | Đơn giá của một sản phẩm |
| CustomerID | String | Mã định danh khách hàng |
| Country | Object | Quốc gia của khách hàng |
| Revenue | Float (float64) | Doanh thu được tính từ số lượng và đơn giá |

**Lưu ý:** Revenue là biến được tạo trong quá trình tiền xử lý, không phải cột gốc của bộ dữ liệu. CustomerID được lưu dưới dạng chuỗi để đảm bảo tính nhất quán của mã định danh và có thể chứa giá trị thiếu trong bộ dữ liệu giao dịch tổng thể.

## 3. Cấu trúc giao dịch

Một hóa đơn có thể chứa nhiều dòng sản phẩm. Mỗi dòng thể hiện một mã sản phẩm, số lượng, đơn giá và thông tin giao dịch tương ứng.

Do đó, một dòng dữ liệu không nhất thiết tương ứng với một hóa đơn hoặc một khách hàng. Một hóa đơn có thể bao gồm nhiều sản phẩm khác nhau và một khách hàng có thể thực hiện nhiều giao dịch.

## 4. Biến doanh thu (Revenue)

Doanh thu của từng dòng giao dịch được xác định theo công thức:

\[
Revenue = Quantity \times UnitPrice
\]

Trong đó:

- Quantity: Số lượng sản phẩm trong dòng giao dịch.
- UnitPrice: Đơn giá của một sản phẩm.
- Revenue: Doanh thu tương ứng với dòng giao dịch.

Biến Revenue được tạo trong quá trình tiền xử lý và được sử dụng để tổng hợp doanh thu theo thời gian, quốc gia và sản phẩm.

## 5. Phạm vi sử dụng dữ liệu

Sau quá trình tiền xử lý, dữ liệu được tổ chức thành hai bộ dữ liệu phục vụ các mục đích phân tích khác nhau:

- **cleaned_retail.parquet:** Chứa các giao dịch bán hàng hợp lệ, bao gồm cả những bản ghi không có CustomerID. Bộ dữ liệu này được sử dụng cho phân tích doanh thu và các nội dung EDA.
- **cleaned_customer_retail.parquet:** Chứa các giao dịch hợp lệ có thông tin CustomerID. Bộ dữ liệu này được sử dụng cho các phân tích liên quan đến khách hàng và phân khúc khách hàng.

Việc tách thành hai bộ dữ liệu giúp đảm bảo các giao dịch hợp lệ vẫn được giữ lại khi phân tích doanh thu, đồng thời đảm bảo dữ liệu định danh khách hàng phù hợp cho các phân tích chuyên sâu về khách hàng.