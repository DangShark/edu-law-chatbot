# ADR-0040: Sửa alias, phạm vi văn bản và quota Tree–Graph v4.2

Ngày: 27/09/2026. Trạng thái: **Đã chấp nhận và triển khai**.

## Bối cảnh

Đối chiếu repo BookRAG tại `D:\BookRAG` và kiểm tra artifact v4.2 cho thấy
Tree/Graph/mapping nhất quán về cấu trúc và provenance, nhưng retrieval có lỗi:
alias `I`/`R` khớp bên trong từ; seed mapping bị sắp theo ID; phạm vi document
được áp dụng sau quota; expansion tiêu quota cho Chapter và node con đã nằm
trong Article aggregate. Đây là lỗi sử dụng artifact, không phải bằng chứng cần
thêm cạnh hoặc xây lại graph. Người thực hiện đã yêu cầu sửa các lỗi này.

## Quyết định

1. Alias dùng Unicode NFC, casefold và word boundary. Alias một ký tự cần ngữ
   cảnh điểm/ký hiệu; alias vị trí ngắn của provision cần ngữ cảnh Điều và các
   vị trí có trong canonical name. Không cho token-overlap phục hồi những alias
   ngắn bị loại. Ambiguity được tính giữa các owner thuộc phạm vi document.
2. Scope theo supporting evidence trước seed/traversal/mapping/RRF limit.
   Concept chung nhiều document vẫn hợp lệ nếu có evidence trong scope; cạnh
   phải có evidence trong scope, kể cả khi endpoint nằm trong scope.
3. Mapping Tree → entity giữ thứ tự relevance của source, ưu tiên mapping trực
   tiếp rồi descendant rồi ancestor và không chọn DOCUMENT làm seed. Neighbor
   traversal ưu tiên token relevance của câu hỏi, sau đó tie-break xác định.
   Approved status, participation, relation allowlist và hop/node bound vẫn áp dụng.
4. Runtime gọi Tree expansion với `article_only=True`: project/filter/dedup
   trước quota; bỏ Article đã có trong nguồn; ưu tiên approved `REFERS_TO` trước
   structural expansion và chọn sibling gần source. Trace giữ source, relation,
   supporting nodes và vị trí raw node được project. Caller mặc định vẫn nhận
   raw Tree node, cùng schema cũ.
5. Reference lookup dùng tối đa 20 graph entity, thay cap trung gian suy ra từ
   `referenced_limit + 1`; quota `referenced_limit` áp dụng trên node/Article đã
   project. Lookup có truncation thì trace phải báo, không giả định đủ reference.
   Các config artifact, max hop/node công khai và quota output không tăng.

## Kiểm chứng và giới hạn

Synthetic tests tái hiện lỗi trước sửa; kiểm thử offline và paired development
pilot dùng cùng corpus/index/config. Artifact và báo cáo lịch sử không bị ghi
đè. Kết quả chi tiết nằm trong `tmp/bookrag-v4-2-review/t73-verification.md`.

Đây là cải thiện tính đúng của retrieval, không phải triển khai đầy đủ thuật toán
PPR/skyline/vector entity resolution của BookRAG. Quality PASS không xác nhận
semantic correctness. Không tune theo gold/test QA, không gọi LLM/VLM/judge live
và không suy ra answer accuracy từ retrieval pilot.
