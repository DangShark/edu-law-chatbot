# ADR-0020: Giới hạn QLoRA và deadline khóa luận

## Trạng thái

Phạm vi model và deadline được người thực hiện yêu cầu ngày 06/09/2026.
Chỉ thay thế phần kích thước model tại ADR-0002; các quyết định kiến trúc khác giữ
nguyên. Lịch tuần, ngân sách giờ và gate bổ sung từ review vẫn là đề xuất.

## Quyết định

- Bỏ Qwen 9B khỏi phạm vi bắt buộc; giữ QLoRA Qwen 2B và 4B.
- Thí nghiệm B có bốn điều kiện `(2B, 4B) × (Base, SFT)` trên cùng fixed evidence.
  Vẫn giữ ba thí nghiệm A/B/C, không thay đổi corpus hoặc runtime architecture.
- T44 được ghi `CANCELLED`, không đánh dấu hoàn thành và không đổi số task khác.
- Deadline là **20/11/2026**, bao gồm implementation, thí nghiệm và báo cáo viết.
- Tên model trong thiết kế không thay cho xác minh checkpoint thực tế: T41 phải
  khóa model ID/revision, license, tokenizer/chat template và khả năng chạy 2B/4B
  trên compute hiện có trước final training. Không tự thay model nếu pilot thất bại.

## Hệ quả

Giảm từ sáu xuống bốn điều kiện generation/evaluation và từ ba xuống hai adapter;
không suy ra tổng thời gian dự án giảm một phần ba. Benchmark, verifier, runtime
và thời gian viết vẫn là các phần việc lớn. Không dùng yêu cầu review này làm
phê duyệt R2, gold benchmark hoặc cho phép gọi LLM/train live.
