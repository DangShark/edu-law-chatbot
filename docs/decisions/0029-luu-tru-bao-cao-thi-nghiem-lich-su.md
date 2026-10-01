# ADR-0029: Đưa báo cáo thí nghiệm lịch sử ra ngoài `data/reports`

## Trạng thái

Được chọn ngày 17/09/2026 để tiếp nối T62/ADR-0028. Không thay kết quả thí
nghiệm, R2 lock, corpus, gold QA hoặc cấu hình runtime.

## Bối cảnh

`data/reports/` chứa báo cáo v1–v4.1 xen với v4.2/v5, báo cáo route hiện hành
và báo cáo rà gold. Một số file v1/v4.1 được R2 lock v1/v2 kiểm SHA-256. Xóa
chúng sẽ làm mất khả năng kiểm provenance; giữ tất cả ở thư mục hiện hành lại
làm mờ bộ report đang dùng.

## Quyết định

1. Giữ 17 file ở gốc: topology/HTML/quality v4.2 và v5, các pilot/comparison
   matched v4.2–v5, input audit v5, route dev hiện hành và báo cáo QC gold.
   Giữ nhánh `bookrag-v5/` gồm report precision v5.
2. Chuyển nguyên byte 35 file lịch sử ở gốc và 3 pilot trong `_archive/` cũ
   sang `output/archives/legacy-reports/`, giữ đường dẫn con của ba file sau.
   ZIP `legacy-reports-complete-2026-09-17.zip` là bản sao thứ hai. Cả hai
   ở ngoài `data/` và bị Git bỏ qua. Đối chiếu SHA-256 đủ 38/38.
3. Giữ nguyên JSON của R2 lock và nội dung report/manifest đã phát hành. Test
   R2 đọc file ở vị trí mới, vẫn đối chiếu hash cũ. CLI so sánh pilot lịch sử
   đọc archive theo mặc định; output chạy lại vào `tmp/legacy-reports/`, không
   ghi đè snapshot đã lưu.
4. Các config/review lịch sử chứa path cũ là dấu vết của lần chạy. Khi tái lập
   pipeline cũ yêu cầu path đó, khôi phục đúng file từ ZIP về path cũ tạm thời
   hoặc truyền path archive nếu công cụ cho phép; không viết lại provenance.

## Hệ quả

Archive/ZIP phải được sao lưu cùng workspace nếu cần tái lập các thí nghiệm
trước v4.2. `data/reports/` gọn hơn nhưng một lệnh tạo report lịch sử với
output path tường minh vẫn có thể tạo file cũ ở đây; nên dùng `tmp/` cho lần
chạy thử. Không suy ra chất lượng v5 tốt hơn từ việc giữ report v5 ở thư mục
hiện hành; mặc định runtime vẫn là v4.2.
