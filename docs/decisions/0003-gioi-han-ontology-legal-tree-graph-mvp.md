# ADR-0003: Giới hạn ontology Legal Tree–Graph cho MVP

## Trạng thái

Đã chấp thuận. Phần cấm dùng LLM trong T05–T12 được thay thế một phần bởi
ADR-0004; phần ranh giới LLM cho T25–T26 được thay thế bởi ADR-0007. Các quyết
định về ontology và Tree vẫn còn hiệu lực.

## Ngày

2026-08-20

## Bối cảnh

Corpus chỉ gồm ba quy chế 3079/2010, 5115/2014 và 3626/2022. Mỗi file Markdown
chứa phần Quyết định ban hành và Quy chế đính kèm; riêng 5115/2014 còn có mục lục
cuối file. Nếu dùng trực tiếp cây `Document→Chapter→Section→Article→Clause→Point`,
các Điều 1–3 của Quyết định có thể trùng đường dẫn với Điều 1–3 của Quy chế.

Specification v0.5.0 cho phép năm loại thực thể và sáu loại quan hệ nhưng chưa có
`REFERS_TO`, trong khi Hierarchical RAG yêu cầu toán tử `REFERENCED_NODES`. Với
dự án cá nhân và corpus nhỏ, kích hoạt toàn bộ ontology sẽ tăng công sức trích
xuất/review mà chưa chứng minh giá trị đối với câu hỏi nghiên cứu.

## Quyết định

### Cây phân cấp

1. Cây là một forest có đúng ba root `DOCUMENT`.
2. Thêm cấp `DOCUMENT_PART` để phân biệt `DECISION_BODY` và
   `ATTACHED_REGULATION`.
3. Các cấp còn lại là `CHAPTER`, `SECTION`, `ARTICLE`, `CLAUSE`, `POINT`; cấp
   không xuất hiện trong nguồn được bỏ qua, không tạo node giả.
4. Chỉ lưu một loại cạnh vật lý có hướng `CONTAINS`. `PARENT`, `CHILDREN` và
   `SIBLINGS` là toán tử suy ra từ `parent_id` và `order`.
5. Mục lục, page header và page footer không tạo lại content node.

### Entity graph MVP

Bốn loại thực thể được kích hoạt:

- `DOCUMENT`
- `PROVISION`
- `LEGAL_CONCEPT`
- `COHORT_PERIOD`

`ORGANIZATION` được giữ ngoài MVP. Tên cơ quan/tổ chức vẫn nằm trong text và
metadata của provision nhưng chưa tham gia graph traversal.

Năm loại quan hệ được kích hoạt:

- `MAPPED_TO`
- `DEFINED_IN`
- `REFERS_TO`
- `APPLIES_TO`
- `SUPERSEDES`

`AMENDS` và `EXCEPTION_TO` được giữ ngoài MVP. Quyết định 685/2013 chỉ được nhắc
trong corpus nên không được dựng thành nội dung hoặc quan hệ sửa đổi chi tiết.
Ngoại lệ nội tuyến được giữ trong nguyên văn/metadata; chỉ xem xét
`EXCEPTION_TO` sau khi development set chứng minh cần cạnh giữa hai provision.

Mọi relation dùng retrieval phải có supporting tree node, provenance, phương
pháp tạo, confidence và review status. Graph chỉ hỗ trợ tìm đường; câu trả lời và
citation luôn lấy từ tree node canonical.

### Ranh giới dùng LLM

- Tạo hierarchy tree, stable ID, `SUPERSEDES`, `APPLIES_TO` và tham chiếu có mẫu
  rõ dùng parser/rule xác định trước.
- LLM không cần thiết trong T05–T12 và không được dùng để sửa hoặc diễn giải lại
  nội dung pháp lý.
- LLM chỉ được cân nhắc từ T25–T26 để đề xuất `LEGAL_CONCEPT`, alias,
  `MAPPED_TO`, `DEFINED_IN` hoặc relation khó phân giải sau khi rule baseline đã
  chạy.
- Output LLM chỉ là candidate `UNREVIEWED`; schema/allowlist/evidence validator
  và review thủ công quyết định candidate có được đưa vào graph hay không.
- Unit test dùng fixture/fake provider, không gọi mạng.

## Các phương án đã cân nhắc

### Giữ nguyên toàn bộ ontology v0.5.0

- Ưu điểm: bao phủ nhiều loại quan hệ hơn ngay từ đầu.
- Nhược điểm: `ORGANIZATION`, `AMENDS`, `EXCEPTION_TO` có ít instance hữu ích
  trong corpus và làm tăng đáng kể khối lượng review.
- Không chọn: không phù hợp cut line của dự án cá nhân.

### Chỉ dùng cây, bỏ entity graph

- Ưu điểm: đơn giản nhất.
- Nhược điểm: loại bỏ thành phần Tree–Graph đã khóa trong ADR-0002 và không còn
  thí nghiệm Hierarchical RAG đã định nghĩa.
- Không chọn: làm thay đổi phương pháp nghiên cứu.

### Lưu nhiều cạnh Tree đối xứng

- Ưu điểm: truy vấn trực tiếp `CHILD_OF`, `NEXT_SIBLING` thuận tiện.
- Nhược điểm: dữ liệu lặp và có thể mất đồng bộ với `parent_id`/`order`.
- Không chọn: các toán tử này suy ra xác định từ một cạnh `CONTAINS`.

## Hệ quả

- Clean-data schema phải hỗ trợ `DOCUMENT_PART` trước khi viết parser.
- `REFERS_TO` là nguồn của toán tử `REFERENCED_NODES`; nó không phải cạnh Tree.
- Graph MVP nhỏ, có thể serialize bằng JSON/NetworkX và review thủ công.
- Standard RAG được hoàn thành trước graph để giữ baseline so sánh độc lập.
- Muốn kích hoạt loại thực thể/quan hệ đã hoãn phải cập nhật Specification và ADR.
