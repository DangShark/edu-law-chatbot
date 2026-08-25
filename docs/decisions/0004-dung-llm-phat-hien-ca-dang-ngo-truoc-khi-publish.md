# ADR-0004: Dùng LLM phát hiện ca đáng ngờ trước khi publish dữ liệu sạch

## Trạng thái

Đã chấp thuận.

## Ngày

2026-08-20

## Bối cảnh

Hierarchy tree được tạo bằng parser/rule xác định để có thể tái lập, nhưng regex và
state machine vẫn có thể phân đoạn sai ở các ca khó như danh sách ký hiệu giống điểm,
Điều trùng số giữa Quyết định và Quy chế đính kèm, nội dung kéo qua trang, mục lục,
bảng hoặc công thức. Chỉ dựa vào validator cấu trúc sẽ không phát hiện được toàn bộ
lỗi ngữ nghĩa hoặc ranh giới nội dung.

Người thực hiện muốn dùng một text LLM dòng Qwen làm lớp kiểm tra bổ sung nhằm tạo
bộ dữ liệu sạch và chính xác trước khi dựng Tree–Graph. ADR-0003 trước đó không dùng
LLM trong T05–T12, nên cần thay đổi rõ ràng ranh giới này mà không biến LLM thành
nguồn sự thật pháp lý.

## Quyết định

1. Parser, stable ID, parent/order và validator cấu trúc vẫn là code xác định. LLM
   không tạo Tree authoritative và không được sửa `sourceText`, `normalizedText`,
   hierarchy hoặc provenance.
2. Sau khi có candidate tree và đã qua schema/structural validator, một text LLM
   dòng Qwen được phép audit node cùng ngữ cảnh parent/sibling/child để **phát hiện
   ca đáng ngờ**.
3. Mỗi finding phải có category allowlist, severity, confidence, lý do, node bằng
   chứng và đoạn trích nguyên văn tồn tại trong audit context. Output không đúng
   schema hoặc trích dẫn không tồn tại bị từ chối toàn bộ.
4. Finding từ LLM luôn có trạng thái `UNREVIEWED`. Không có finding không đồng nghĩa
   node đã đúng; confidence cao cũng không tự động phê duyệt hoặc sửa dữ liệu.
5. Người thực hiện khóa luận duyệt các finding và các ca bắt buộc review. Chỉ dữ liệu
   vượt qua deterministic gate và human-review gate mới được publish để lập index.
6. Model/base URL/API key được cấu hình qua environment. Mẫu cấu hình dùng model ID
   Qwen Max hiện hành đã kiểm tra từ tài liệu Alibaba; code không khóa cứng model để
   có thể đổi snapshot mà không thay business logic.
7. Unit test dùng fake/HTTP mock, không gọi mạng. Live audit là lệnh opt-in và không
   được chạy khi thiếu key, base URL hoặc model.

Luồng kiểm soát:

```text
Markdown → deterministic parser → candidate Tree → schema/structural validator
         → Qwen suspicious-case audit → human review → publish clean Tree
         → entity/relation extraction → Graph
```

## Các phương án đã cân nhắc

### Để LLM trực tiếp tạo hoặc sửa Tree

- Ưu điểm: ít code parser hơn và có thể xử lý ngôn ngữ linh hoạt.
- Nhược điểm: khó tái lập, có nguy cơ diễn giải lại nội dung pháp lý và khó xác định
  thay đổi nào tạo ra lỗi.
- Không chọn: mâu thuẫn mục tiêu provenance và khả năng bảo vệ phương pháp.

### Chỉ dùng regex và review thủ công

- Ưu điểm: đơn giản, không phát sinh chi phí API.
- Nhược điểm: người làm khóa luận phải tự tìm mọi lỗi trong toàn bộ corpus; các lỗi
  ranh giới/ngữ nghĩa không vi phạm schema dễ bị bỏ sót.
- Không chọn: LLM audit có thể ưu tiên hóa danh sách review mà vẫn giữ người duyệt
  làm điểm quyết định cuối.

### Tự động chấp nhận theo confidence

- Ưu điểm: giảm công sức review.
- Nhược điểm: confidence của model không phải xác suất đúng đã hiệu chuẩn và có thể
  tạo false negative/false positive.
- Không chọn: không phù hợp yêu cầu độ chính xác của dữ liệu pháp lý.

## Hệ quả

- ADR này thay thế **chỉ phần cấm dùng LLM trong T05–T12** của ADR-0003. Ranh giới
  dùng LLM để tạo candidate entity/relation ở T25–T26 vẫn giữ nguyên.
- T05 có thêm contract audit độc lập; T12 thực thi audit trên candidate tree, tổng
  hợp review và kiểm tra gate trước khi publish.
- Báo cáo audit phải lưu model ID, prompt version và finding có bằng chứng, nhưng
  không lưu API key, raw reasoning/chain-of-thought hoặc cho nội dung nguồn điều
  khiển filesystem/network.
- Chất lượng cuối vẫn cần golden fixture, validator toàn bộ và human review; LLM là
  lớp phát hiện bổ sung, không phải validator duy nhất.
