# Hướng dẫn sử dụng `src/business_strategy.py` (TV4 bàn giao cho TV5)

## 1. Tệp đầu vào và đầu ra

| Tệp | Vai trò | Người tạo |
|---|---|---|
| `data/processed/cleaned_customer_retail.parquet` | Giao dịch của khách có CustomerID | TV1 |
| `data/processed/customer_segments.csv` | RFM + ClusterID + SegmentName | TV2 |
| `data/processed/association_rules.csv`, `product_catalog.csv` | Luật kết hợp và danh mục sản phẩm | TV3 |
| `data/processed/segment_profiles.csv` | Đặc điểm định lượng từng phân khúc | TV4 |
| `data/processed/business_strategy.csv` | Mục tiêu, hành động, căn cứ RFM từng phân khúc | TV4 |
| `data/processed/priority_customers.csv` | Khách ưu tiên (có `PriorityRank`: 1 = Nhóm B, 2 = Nhóm A) | TV4 |
| `data/processed/strategy_evaluation.csv` | So sánh ngưỡng Recency, căn cứ chọn ngưỡng | TV4 |

Mọi CSV của TV4 mã hóa UTF-8-SIG. Khi đọc, luôn dùng `dtype={"CustomerID": str}`.

## 2. Ba hàm giao tiếp

### `get_segment_strategy(cluster_id, strategy_df, profile_df, df_customer, rules_df, catalog_df)`
- `df_customer` phải là giao dịch đã gắn cột `ClusterID` (merge với `customer_segments.csv` theo CustomerID). Thiếu cột này sẽ ném `ValueError`.
- Trả về dict: `cluster_id, segment_name, profile, strategy, representative_basket, basket_note, recommendations, message`.
- Cụm không tồn tại trả `None`. Không có luật phù hợp thì `recommendations` rỗng và `message` có nội dung.

### `get_customer_360_profile(customer_id, df_customer, segments_df, strategy_df, rules_df, catalog_df)`
- `customer_id` nhận chuỗi hoặc số; `"12347"`, `"12347.0"`, `12347` cho cùng kết quả.
- Trả về dict 6 khối: `rfm, segment, frequent_products, latest_invoice, personalized_recommendations, strategy` (kèm `customer_id`, `recommendation_message`).
- Rỗng, `None`, NaN, khoảng trắng hoặc ID không tồn tại trả `None` (trang hiển thị cảnh báo, không lỗi).
- Gợi ý cá nhân hóa chỉ dùng hóa đơn thực tế gần nhất, không gộp lịch sử.

### `export_campaign_plan(priority_df, segment_filter=None)`
- `segment_filter`: `None`, `""`, `"Tất cả"`, một tên phân khúc hoặc danh sách tên.
- Trả DataFrame: các cột bắt buộc (`CAMPAIGN_REQUIRED_COLS`) đứng trước, cột bổ sung đứng sau. Lọc ra rỗng vẫn giữ đủ cột.
- Thiếu cột bắt buộc ném `ValueError` nêu tên cột; đầu vào không phải DataFrame ném `TypeError`.
- Để tải file: `campaign_plan_to_csv_bytes(plan)` trả bytes UTF-8-SIG dùng cho `st.download_button`.

## 3. Ví dụ chạy

```python
import pandas as pd
from src.business_strategy import get_segment_strategy, get_customer_360_profile, export_campaign_plan

P = "data/processed/"
seg = pd.read_csv(P + "customer_segments.csv", dtype={"CustomerID": str})
tx = pd.read_parquet(P + "cleaned_customer_retail.parquet")
tx["CustomerID"] = tx["CustomerID"].astype(str).str.strip()
tx_c = tx.merge(seg[["CustomerID", "ClusterID"]], on="CustomerID")
rules, cat = pd.read_csv(P + "association_rules.csv"), pd.read_csv(P + "product_catalog.csv", dtype={"StockCode": str})
prof, strat = pd.read_csv(P + "segment_profiles.csv"), pd.read_csv(P + "business_strategy.csv")

print(get_segment_strategy(0, strat, prof, tx_c, rules, cat)["segment_name"])
print(get_customer_360_profile("12347", tx, seg, strat, rules, cat)["rfm"])
prio = pd.read_csv(P + "priority_customers.csv", dtype={"CustomerID": str})
print(len(export_campaign_plan(prio, "Tất cả")))
```

## 4. Việc TV5 cần làm khi tích hợp
1. `main.py` trong gói này đã đăng ký thử Trang 4. TV5 đối chiếu với `main.py` chính của nhóm rồi gộp, tránh ghi đè lẫn nhau. Trang 4 không gọi `st.set_page_config`.
2. Trang 4 tự đọc dữ liệu từ `data/processed/` và không cần thêm gì vào `src/config.py`.
3. Nút từ Trang 2 sang Trang 4 (tùy chọn, cần TV2 hoặc TV5 thêm vào Trang 2): gán `st.session_state["selected_customer_id"] = customer_id` rồi `st.switch_page("pages/4_Chien_luoc_kinh_doanh.py")`. Trang 4 cũng nhận `?customer_id=12347` trên đường dẫn.
4. Thiết kế `tests/test_business_strategy.py` và đưa vào pipeline kiểm thử, dựa trên danh sách ca ở mục 6.

## 5. Lưu ý diễn giải
- Giỏ hàng đại diện là Top-K sản phẩm theo số hóa đơn của phân khúc, không phải hóa đơn thực tế.
- Các chiến lược là đề xuất dựa trên dữ liệu lịch sử, không phải dự báo rời bỏ và không cam kết tăng doanh thu (không có thử nghiệm A/B).

## 6. Danh sách ca cần kiểm thử (để TV5 thiết kế test)

| Hàm | Ca cần kiểm tra | Kết quả mong đợi |
|---|---|---|
| `normalize_customer_id` | `"17850"`, `"17850.0"`, `" 17850 "`, `17850`, `17850.0` | Đều ra `"17850"` |
| `normalize_customer_id` | `""`, `"   "`, `None`, NaN, `"nan"` | `None` |
| `get_segment_strategy` | Cụm hợp lệ (mỗi ClusterID) | Dict đủ khóa, giỏ đại diện không rỗng, `basket_note` có "không phải hóa đơn thực tế" |
| `get_segment_strategy` | Cụm không tồn tại (`999`, `"abc"`) | `None` |
| `get_segment_strategy` | `df_customer` thiếu cột `ClusterID` | `ValueError` |
| `get_segment_strategy` | `rules_df` rỗng | Không lỗi; `recommendations` rỗng và `message` có nội dung |
| `get_customer_360_profile` | ID hợp lệ (ví dụ `12347`) | Dict đủ 6 khối; giỏ gợi ý chỉ gồm mã của hóa đơn gần nhất; gợi ý không chứa sản phẩm đã có trong giỏ |
| `get_customer_360_profile` | ID rỗng, `None`, NaN, không tồn tại | `None` |
| `get_customer_360_profile` | Khách có hóa đơn gần nhất chỉ 1 sản phẩm (ví dụ `12346`) | Không lỗi |
| `export_campaign_plan` | `None`, `""`, `"Tất cả"` | Giữ nguyên số dòng |
| `export_campaign_plan` | Tên phân khúc, danh sách tên | Chỉ giữ các dòng khớp |
| `export_campaign_plan` | Phân khúc không có khách | DataFrame rỗng nhưng đủ cột |
| `export_campaign_plan` | Thiếu cột bắt buộc / không phải DataFrame | `ValueError` nêu tên cột / `TypeError` |
| `campaign_plan_to_csv_bytes` | Bảng bình thường và bảng rỗng | Bytes bắt đầu bằng BOM UTF-8-SIG, tiếng Việt đọc lại đúng |
