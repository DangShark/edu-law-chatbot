# ADR-0016: Khóa publication Graph v4 và retrieval cho câu hỏi so sánh

## Trạng thái

Đã chấp thuận ngày 30/08/2026. ADR này bổ sung publication gate của ADR-0011,
quy trình Graph v4 của ADR-0015 và khóa kỹ thuật R2 của ADR-0012. Việc chấp thuận
quyết định kỹ thuật này không thay thế phê duyệt Checkpoint R2-v2 của người thực hiện.

## Bối cảnh

Graph v4 sau relation review và selective isolate repair có 1.250 `PROVISION`,
nhưng quality gate phát hiện 10 provision mới chưa có `MAPPED_TO` tới `DOCUMENT`.
Đây là lỗi ownership cấu trúc tại ranh giới publication: relation ngữ nghĩa hợp lệ
không chứng minh provision đã thuộc đúng logical document. Nếu bỏ qua lỗi này,
entity–Tree mapping và citation provenance có thể không đầy đủ.

Sau khi đóng ownership, paired pilot vẫn cho thấy câu hỏi nêu rõ nhiều năm có thể
được xếp hạng thiên về một văn bản. Graph giàu hơn tạo nhiều evidence hợp lệ nhưng
không tự bảo đảm top-k chứa evidence của từng năm được hỏi. Cần một policy hẹp,
có trace và không ảnh hưởng câu hỏi thông thường.

## Quyết định

### 1. Publication Graph v4 phải đóng ownership

- Mỗi active `PROVISION` phải có đúng một `MAPPED_TO` tới `DOCUMENT` cùng nguồn.
- Trường hợp thiếu ownership được tạo thành context riêng và gửi tới LLM; rule chỉ
  xác định gap, validate endpoint/evidence/document và không tự sinh relation.
- Candidate `MAPPED_TO` chỉ được publish sau second-pass review `APPROVED`.
- Publisher final phải kiểm hash Graph/Mapping/manifest nguồn, candidate và review;
  sau khi áp dụng phải kiểm lại ownership toàn bộ catalog rồi sinh đồng bộ Graph,
  Mapping và publication manifest mới.
- Graph đã repair isolate vẫn được giữ làm artifact trung gian; retrieval chỉ dùng
  `clean-graph-v4-final.json` và `entity-tree-mapping-v4-final.json`.

### 2. Isolate còn lại được giữ có chủ đích

- Không ép full isolate hoặc semantic isolate về 0 bằng mention, co-occurrence,
  similarity hay cạnh suy diễn yếu.
- Một isolate đã có disposition cuối `JUSTIFIED_RETRIEVAL_ONLY` vẫn là entity hợp lệ:
  resolver được phép ánh xạ về evidence Tree nhưng traversal không mở rộng từ nó.
- Publication yêu cầu không còn isolate chưa phân loại hoặc endpoint thiếu; topology
  chỉ là chỉ báo cấu trúc, không thay thế precision và provenance review.

### 3. Coverage câu hỏi so sánh chỉ kích hoạt khi năm được nêu rõ

- Final selector chỉ áp dụng khi câu hỏi chứa ít nhất hai năm thuộc corpus khóa
  (`2010`, `2014`, `2022`).
- Top-k phải cố gắng giữ evidence đại diện cho từng năm được nêu; candidate Standard
  RAG được dùng để bù văn bản thiếu và thay candidate thấp nhất của văn bản đang
  được đại diện dư thừa.
- Policy không kích hoạt với câu hỏi không nêu nhiều năm, không suy đoán cohort và
  không thay đổi graph, mapping hoặc điểm relevance gốc.
- Mọi lựa chọn vẫn giữ retrieval trace; câu hỏi mơ hồ về thời điểm tiếp tục thuộc
  trách nhiệm Clarification ở workflow sau này.

### 4. Khóa kỹ thuật R2-v2 tách khỏi phê duyệt của người thực hiện

- `r2-lock-v2.json` khóa hash của Tree, development set, index, Graph/Mapping final,
  redirect, audit isolate, quality/topology report, retrieval config, pilot và review.
- Trạng thái trước phê duyệt là `READY_FOR_USER_APPROVAL`, không phải `LOCKED`.
- Sau khi người thực hiện duyệt, benchmark trở thành test-only; không dùng kết quả
  benchmark để tune graph, retrieval hoặc query policy đã khóa.

## Hệ quả

- Publication có thêm một vòng sửa ownership nhỏ nhưng loại bỏ trạng thái mapping
  không đầy đủ trước retrieval.
- Graph final có thể vẫn còn isolate hợp lệ; điều này được giải thích bằng audit
  disposition thay vì che bằng cạnh chất lượng thấp.
- Recall@5 của câu hỏi so sánh rõ năm được bảo vệ mà không làm thay đổi hành vi
  câu hỏi thường. Policy này không giải quyết câu hỏi thời gian mơ hồ.
- Mọi thay đổi artifact/config đã khóa sau phê duyệt làm test lock thất bại và phải
  mở một quyết định/review mới.

## Phương án không chọn

### Tự sinh `MAPPED_TO` bằng metadata

Metadata đủ để phát hiện gap nhưng trái quyết định toàn bộ candidate relation phải
do LLM sinh và bỏ qua review gate đã khóa.

### Xóa mọi isolate còn lại

Làm giảm coverage khái niệm có evidence hợp lệ và biến topology thành mục tiêu thay
cho chất lượng hỏi đáp.

### Luôn ép đa dạng document trong top-k

Làm giảm precision cho câu hỏi một văn bản hoặc không mang ý nghĩa so sánh. Policy
chỉ được kích hoạt bởi ít nhất hai năm được nêu trực tiếp.
