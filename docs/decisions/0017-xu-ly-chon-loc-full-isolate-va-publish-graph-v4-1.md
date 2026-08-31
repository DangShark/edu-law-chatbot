# ADR-0017: Xử lý chọn lọc full isolate và publish Graph v4.1

## Trạng thái

Đã chấp thuận ngày 30/08/2026. ADR này bổ sung ADR-0015 và ADR-0016; không thay đổi
ontology sáu relation đã khóa và không thay thế phê duyệt Checkpoint R2-v2 của người
thực hiện.

## Bối cảnh

Graph v4 final đạt quality gate nhưng còn bảy `LEGAL_CONCEPT` có degree bằng 0. Audit
trước đó đã xếp cả bảy vào `JUSTIFIED_RETRIEVAL_ONLY`, nhưng kiểm tra thủ công sâu hơn
cho thấy các ca này không đồng nhất: có khái niệm hợp lệ cần giữ, một biến thể đồng
nghĩa cần gộp, hai cụm mô tả không nên là entity độc lập và hai ca có khả năng thiếu
relation cần được LLM kiểm tra lại với evidence chéo.

Mục tiêu không phải đưa isolate về 0. Mục tiêu là mỗi isolate có một quyết định phù hợp
với bằng chứng, đồng thời Graph, mapping và redirect vẫn tái lập và không làm giảm chất
lượng retrieval.

## Quyết định

### 1. Mỗi full isolate phải có đúng một hành động

- `KEEP_RETRIEVAL_ONLY`: giữ entity và mapping nhưng không tạo cạnh yếu.
- `MERGE`: gộp alias, evidence và mapping vào canonical entity cùng kiểu; thêm redirect
  không cycle/dangling.
- `RETIRE_NOISE`: bỏ entity khỏi active Graph/mapping nhưng giữ lý do trong cleanup
  plan và publication manifest.
- `ADD_APPROVED_RELATION`: chỉ thêm relation do LLM đề xuất, validator chấp nhận và
  second-pass reviewer duyệt.

Cleanup plan phải khóa hash Graph, mapping, redirect, relation candidate và final
review; đồng thời phủ chính xác tập full isolate của Graph nguồn.

### 2. Relation repair dùng context chọn lọc có evidence chéo

- Rule chỉ chọn target, endpoint và Tree node; không quyết định relation type và không
  tự sinh cạnh.
- Batch `SELECTIVE_CASES` khóa hash Tree/Graph và chỉ gửi các endpoint đã xác định tới
  DeepSeek-V4-Flash.
- Full run nhỏ được chạy trực tiếp, không tạo năm smoke context giả chỉ để thỏa contract
  của batch lớn.
- Candidate vẫn `UNREVIEWED` cho tới khi qua graph-review độc lập.

Hai ca được kiểm tra lại cho kết quả: `REGULATES` từ Điểm c Khoản 1 Điều 44 tới
“Tín chỉ không đạt” được duyệt; `DEFINED_IN` từ “hình thức đào tạo” tới Điều 7 bị bác
vì điều khoản chỉ liệt kê các hình thức, không định nghĩa khái niệm. Quyết định bị bác
không được phục hồi thủ công để làm đẹp topology.

### 3. Kết quả xử lý bảy isolate

- Giữ retrieval-only: “hệ thống tín chỉ”, “hình thức đào tạo” và “Khung năng lực ngoại
  ngữ 6 bậc dùng cho Việt Nam”.
- Gộp “hình thức chính quy” vào “Đào tạo chính quy”.
- Retire hai cụm mô tả: “tình hình sinh viên có việc làm đúng chuyên môn sau tốt
  nghiệp” và “Chương trình đào tạo chính quy”.
- Thêm relation `REGULATES` đã duyệt cho “Tín chỉ không đạt”.

Graph v4.1 vì vậy còn ba full isolate có chủ đích, không phải 0.

### 4. Publication và retrieval phải được kiểm tra lại đồng bộ

Publisher sinh cùng lúc `clean-graph-v4-1.json`, `entity-tree-mapping-v4-1.json`,
`entity-redirects-v4-1.json` và manifest hash-bound. Quality, topology, visualization
và paired pilot phải chạy lại trước khi cập nhật R2 lock.

## Hệ quả

- Active Graph giảm từ 1.667 xuống 1.664 entity, tăng từ 2.576 lên 2.577 relation và
  giảm full isolate từ 7 xuống 3.
- Quality report vẫn `PASS`; 1.250/1.250 `PROVISION` giữ ownership, mapping không
  dangling và giant component tăng từ 99,58% lên 99,82%.
- Hai lần paired pilot v4.1 có cùng result signature, Recall@5 vẫn `1,0000` và không có
  regression so với v4.
- Ba isolate còn lại là kết quả mô hình hóa có giải thích, không phải lỗi chưa xử lý.

## Phương án không chọn

### Ép duyệt `DEFINED_IN` cho “hình thức đào tạo”

Second-pass reviewer đã bác vì enumeration không đủ chứng minh định nghĩa. Ép duyệt sẽ
phá vỡ review gate và làm giảm độ chính xác ngữ nghĩa.

### Xóa cả bảy isolate

Làm mất các khái niệm có evidence hợp lệ và hữu ích cho resolver/retrieval.

### Thêm relation type hoặc mention/co-occurrence edge chỉ cho bảy ca

Làm nở ontology để giải quyết topology cục bộ, chưa có benchmark chứng minh lợi ích và
không phù hợp phạm vi MVP hiện tại.
