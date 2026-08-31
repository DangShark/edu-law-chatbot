# ADR-0014: Sửa coverage có kiểm soát và xuất bản Graph v3

## Trạng thái

Đã chấp thuận và triển khai ngày 27/08/2026. ADR này bổ sung ADR-0011 và
ADR-0013; không thay đổi ontology sáu relation, ranh giới corpus hoặc nguyên tắc
LLM tạo candidate và reviewer quyết định cuối.

## Bối cảnh

Clean Graph v2 có 839 entity và 1.171 relation, giant component 815 entity, 22
entity cô lập và một component hai entity. Audit nguyên nhân xác nhận ba
`PROVISION` thuộc Điều 27 của 3079/2010 thiếu `MAPPED_TO`; 21 concept cô lập còn
lại hoặc chưa có quan hệ trực tiếp đủ bằng chứng, hoặc context không có
`PROVISION` canonical hợp lệ làm endpoint. Việc xóa toàn bộ isolate, thêm
co-occurrence/mention edge hoặc để rule tự vá cạnh đều có thể làm đẹp topology
nhưng làm giảm khả năng giải thích và độ chính xác pháp lý.

## Quyết định

### 1. Closed coverage theo audit target

- Batch repair chỉ nhắm `PROVISION` thiếu ownership và `LEGAL_CONCEPT` full-isolate.
- Mỗi context có đúng một `auditEntityId`; output LLM phải có đúng một disposition:
  `PROPOSED_RELATION`, `NO_VALID_RELATION` hoặc `ENTITY_REVIEW`.
- Mỗi relation được đề xuất phải chạm audit target và chỉ dùng endpoint trong
  canonical catalog/context. Khi không có `PROVISION` cục bộ, retry phải yêu cầu
  `ENTITY_REVIEW`, không cho phép bịa entity ID.
- Rule chỉ phát hiện coverage gap, chuẩn bị context và validate. Rule không tạo
  hoặc vá relation.

### 2. Review và publication là additive repair

- Candidate repair vẫn là `LLM`/`UNREVIEWED`, qua LLM second-pass và reviewer
  proxy trước khi publish.
- Graph v3 giữ nguyên toàn bộ entity/relation đã duyệt của Graph v2, chỉ thêm
  relation repair `APPROVED`; relation bị bác được ghi unresolved.
- Publisher khóa hash Graph v2, mapping v2, unresolved v2, canonical catalog,
  extraction report, candidate và final review. Không ghi đè artifact v2.
- Mỗi `PROVISION` active phải có đúng một `MAPPED_TO` tới `DOCUMENT` cùng nguồn.
  Sai, thiếu hoặc nhiều ownership làm publication/audit fail-closed.

### 3. Isolate là trạng thái chất lượng, không phải mục tiêu phải xóa hết

`RETRIEVAL_ONLY` vẫn được giữ nếu entity có evidence Tree nhưng không có relation
ngữ nghĩa đủ mạnh. `NO_VALID_RELATION` và `ENTITY_REVIEW` được lưu thành report để
giải thích vì sao node còn cô lập. Không thêm `MENTIONED_IN`, similarity hoặc
co-occurrence relation.

### 4. Trực quan hóa ba lớp

- `FULL`: chỉ sáu relation vật lý của Entity Graph.
- `SEMANTIC`: bỏ `MAPPED_TO`, dùng để đánh giá connectivity có ý nghĩa retrieval.
- `GROUNDING`: bổ sung Tree node, `PARENT_OF` và `SUPPORTED_BY` ảo từ mapping.

`PARENT_OF`/`SUPPORTED_BY` chỉ phục vụ provenance và trực quan hóa, không persist
vào clean graph, không traversal và không tính vào semantic convergence.

## Kết quả

Repair extraction hoàn tất 30/30 context: 10 `PROPOSED_RELATION`, 18
`NO_VALID_RELATION`, 2 `ENTITY_REVIEW`. Second-pass duyệt 8/11 relation và bác 3.
Graph v3 có 839 entity, 1.179 relation, ownership 624/624; full isolate giảm từ 22
còn 17, component hai node không còn và giant component tăng lên 822/839 (98,0%).
Semantic view vẫn có 320 isolate, phản ánh graph pháp lý thưa thay vì bị che bởi
grounding edge. Quality audit cuối đạt `PASS`.

## Hệ quả

- Topology full tốt hơn nhưng không được diễn giải thành độ đúng hỏi đáp; paired
  retrieval pilot vẫn bắt buộc trước khi khóa R2 mới.
- Hai `ENTITY_REVIEW` là debt về canonical endpoint, không được tự động sửa trong
  retrieval.
- Graph v2 tiếp tục là baseline tái lập; Graph v3 là candidate hiện hành cho bước
  traversal/pilot kế tiếp.
