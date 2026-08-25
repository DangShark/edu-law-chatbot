# ADR-0011: Khóa review gate và publish clean graph T27

## Trạng thái

Đã chấp thuận. ADR này bổ sung ADR-0007, ADR-0009 và ADR-0010; không thay đổi
ontology bốn entity/năm relation hay candidate extraction T25–T26.

## Ngày

2026-08-24

## Bối cảnh

T25–T26 sinh 860 entity candidate và 911 relation candidate bằng
`DeepSeek-V4-Flash`. Schema, allowlist, endpoint policy và evidence nguyên văn đã
loại output hỏng về cấu trúc, nhưng không chứng minh ngữ nghĩa của từng candidate.
Review mẫu relation đã phát hiện 4 false positive trong 39 mẫu, nên không được đổi
toàn bộ candidate từ `UNREVIEWED` sang `APPROVED` theo batch.

Người dùng không có đủ thời gian duyệt thủ công 1.771 candidate và đã ủy quyền cho
Codex đóng vai trò `human-review` với quyền truy cập model API. Cần một quy trình
vừa tận dụng LLM cho toàn bộ tập, vừa giữ quyết định cuối, hiệu chỉnh và provenance
có thể kiểm tra khi bảo vệ khóa luận.

## Quyết định

1. Chạy một lượt phản biện LLM độc lập trên toàn bộ candidate. Mỗi response phải
   phủ đúng tập ID trong request, đúng schema, không được thêm candidate và chỉ
   được dùng evidence/context từ clean Tree. Runner có checkpoint, retry và từ
   chối publish nếu còn batch failure.
2. LLM chỉ tạo proposal. Quyết định cuối cần xác nhận rõ của reviewer
   `codex-human-review-proxy`, đúng phạm vi người dùng đã ủy quyền. Các hiệu chỉnh
   của proxy nằm trong artifact riêng, được sắp xếp, khóa bằng SHA-256 của proposal
   report và lưu lý do cho từng candidate.
3. Final review manifest phải phủ đúng 860 entity và 911 relation, khóa hash của
   clean Tree, hai candidate set, proposal report và override set. Thiếu/thừa/trùng
   ID hoặc hash không khớp làm pipeline dừng.
4. Graph builder chỉ publish candidate có quyết định `APPROVED`. Relation dù được
   duyệt vẫn bị loại nếu một endpoint không được duyệt. Evidence phải còn nguyên
   văn trong đúng clean Tree node và hướng/kiểu endpoint phải tuân ADR-0010.
5. Builder xuất bốn artifact xác định: `clean-graph.json`,
   `entity-tree-mapping.json`, `graph-unresolved.json` và
   `clean-graph.manifest.json`. Rebuild cùng input phải giữ nguyên byte/hash; graph
   phải nạp được bằng NetworkX và không có dangling endpoint.
6. Candidate artifact T25–T26 tiếp tục giữ `UNREVIEWED` để bảo toàn provenance.
   Trạng thái `APPROVED` chỉ xuất hiện trong clean graph đã publish; trường
   `reviewStatus: UNREVIEWED` trong `clean-tree.json` không phải lỗi graph review.

## Các phương án đã cân nhắc

### Tự động duyệt mọi candidate hợp lệ schema

- Ưu điểm: nhanh và không cần lượt gọi bổ sung.
- Nhược điểm: bốn false positive trong review mẫu chứng minh validation cấu trúc
  không thay thế được đánh giá ngữ nghĩa.
- Không chọn: có thể đưa quan hệ sai vào retrieval.

### Chỉ dùng kết quả phản biện LLM làm quyết định cuối

- Ưu điểm: phủ toàn bộ tập với ít công sức.
- Nhược điểm: model extraction và model review cùng họ có lỗi tương quan; lượt
  phản biện cũng đã loại quá chặt một số provision/definition hợp lệ và chấp nhận
  một cohort chung chung.
- Không chọn: proposal cần lớp adjudication và artifact hiệu chỉnh riêng.

### Duyệt thủ công toàn bộ 1.771 candidate

- Ưu điểm: độc lập hơn với model.
- Nhược điểm: không phù hợp quỹ thời gian của khóa luận và vẫn dễ có lỗi thao tác
  nếu không có manifest/coverage gate.
- Không chọn cho MVP; thay bằng LLM phủ toàn bộ, kiểm tra proxy có chủ đích và
  deterministic fail-closed gates.

## Hệ quả

- Retrieval chỉ nhìn thấy clean graph đã duyệt; candidate và proposal không phải
  index đầu vào.
- Quyết định proxy minh bạch, có thể truy ngược proposal, override, evidence và
  source hash khi giải trình trước hội đồng.
- Vẫn còn rủi ro sai ngữ nghĩa do review phụ thuộc LLM. Benchmark và error analysis
  phải đo tác động đầu-cuối; không được mô tả graph là ground truth tuyệt đối.
- Khi clean Tree hoặc candidate set đổi, toàn bộ final review/build bị vô hiệu theo
  hash và phải chạy lại.

## Kết quả triển khai

- Lượt proposal v3 hoàn tất 104/104 batch, 0 failure và phủ 1.771/1.771 candidate.
- Proxy áp dụng 66 hiệu chỉnh có lý do và hash-bound. Final review chấp nhận 854/860
  entity và 869/911 relation; 6 entity cùng 42 relation bị đưa vào unresolved report.
- Clean graph có 854 node, 869 edge, đúng ba `DOCUMENT`; mọi item đều `APPROVED`,
  không có dangling endpoint và nạp được bằng NetworkX.
- Rebuild bốn artifact giữ nguyên SHA-256; hash clean graph là
  `8727f4a03133cba7fd1e90bcd57eaf36804dc41208ee67ed6b92bcaf65f9fd95`.
