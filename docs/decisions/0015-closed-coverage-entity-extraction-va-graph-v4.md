# ADR-0015: Closed-coverage Entity Extraction và rebuild Graph v4

## Trạng thái

Đã chấp thuận ngày 28/08/2026. ADR này thay thế giới hạn tám entity mỗi Điều của
ADR-0009 cho lượt Entity Extraction v4. Các ràng buộc corpus, ontology entity,
relation, evidence và review gate của ADR-0007, ADR-0010, ADR-0011, ADR-0013 và
ADR-0014 vẫn có hiệu lực.

## Bối cảnh

Prompt Entity Extraction v3 giới hạn tối đa tám entity cho mỗi context Điều nhằm
tránh response bị cắt sau pilot 4.096 output token. Biện pháp này giúp batch ổn
định nhưng biến ngân sách response thành trần coverage: 73/167 context chạm đúng
tám entity. Một số Điều dài tạo được `LEGAL_CONCEPT` nhưng thiếu `PROVISION` làm
endpoint, khiến relation extraction không thể tạo `DEFINED_IN` hoặc `REGULATES`.

Graph v3 có 17 full isolate và 320 semantic isolate. Semantic isolate gồm 303
`PROVISION` chỉ có `MAPPED_TO` và 17 `LEGAL_CONCEPT` không có cạnh. Không thể coi
toàn bộ chúng là relation bị thiếu, nhưng cũng không thể chấp nhận việc extractor
âm thầm bỏ qua node mục tiêu.

## Quyết định

### 1. Hai pass entity độc lập

- Pass `PROVISION` chỉ đề xuất `PROVISION`.
- Pass `CONCEPT` chỉ đề xuất `LEGAL_CONCEPT` và `COHORT_PERIOD`.
- Context được chia theo nhóm node pháp lý nhỏ. Mỗi context giữ node cha cần thiết
  làm ngữ cảnh nhưng chỉ `targetNodeIds` mới được tính coverage.
- Không còn giới hạn số entity trên toàn Điều. Giới hạn an toàn áp dụng bằng kích
  thước context, số target mỗi request và schema output, không bằng cách cho phép
  bỏ qua target.

### 2. Closed disposition cho từng target

Mỗi target phải có đúng một disposition:

- `PROPOSED_ENTITY`: có ít nhất một candidate mới dùng evidence tại target;
- `COVERED_BY_EXISTING_ENTITY`: target đã được canonical entity hiện có bao phủ;
- `NO_ENTITY_REQUIRED`: node không cần entity thuộc pass hiện tại;
- `ENTITY_REVIEW`: node/entity có mâu thuẫn, trùng hoặc cần quyết định riêng.

Thiếu, thừa hoặc lặp disposition làm response fail-closed. Rule chỉ chia context,
kiểm coverage/schema/evidence và không tạo entity.

### 3. DeepSeek-V4-Flash và quy trình live

Tiếp tục dùng `DeepSeek-V4-Flash` qua provider FPT đã cấu hình. Live run phải qua
smoke, checkpoint/resume và retry có giới hạn. Candidate vẫn là
`LLM`/`UNREVIEWED`; output hợp lệ về JSON không được tự động publish.

### 4. Graph v4 là full rebuild của tầng graph

Clean Tree hiện hành là input bất biến. Entity v4 sau identity/review trở thành
canonical catalog mới; relation phải được trích xuất và review lại trên catalog
này. Graph v3 được giữ làm baseline, không bị ghi đè.

Relation v4 thay chiến lược một Điều/request của ADR-0010 bằng partition có kiểm
soát tại biên `ARTICLE`/`CLAUSE`/`POINT` khi workload vượt ngưỡng. Mỗi part giữ
ancestor cần thiết; phép hợp các part phải phủ đúng toàn bộ node và local entity
của context gốc. Catalog chỉ gồm ba `DOCUMENT`, local entity và `PROVISION` thuộc
Điều được dẫn chiếu trực tiếp trong text. Rule chỉ chọn catalog/chia context và
không được sinh relation. Cấu hình vận hành hiện tại giới hạn mỗi request ở 15
local entity, 24 cặp `LEGAL_CONCEPT × PROVISION`, 8 node và tích
`node × PROVISION <= 32`; mọi part đều phải được gửi tới DeepSeek. Runner chạy
tuần tự, checkpoint từng context và retry riêng HTTP 524 vì FPT gateway không ổn
định khi chạy đồng thời.

Phải sinh mới đồng bộ:

- `clean-graph-v4.json`;
- `entity-tree-mapping-v4.json`;
- redirect, disposition và unresolved artifact v4;
- manifest/hash, quality report và visualization v4.

Không chạy lại PDF → Markdown, clean Tree hoặc Standard RAG index nếu hash Tree
không đổi.

### 5. Isolate được xử lý có chọn lọc

Sau khi publish candidate Graph v4, mỗi isolate phải được gán đúng một trạng thái:

- `INVALID_OR_DUPLICATE`;
- `MISSING_ENTITY_ENDPOINT`;
- `MISSED_RELATION`;
- `JUSTIFIED_RETRIEVAL_ONLY`;
- `ONTOLOGY_GAP`.

Chỉ hai trạng thái `MISSING_ENTITY_ENDPOINT` và `MISSED_RELATION` được đưa vào
repair extraction. `INVALID_OR_DUPLICATE` đi qua identity review;
`JUSTIFIED_RETRIEVAL_ONLY` được giữ để resolve trực tiếp về Tree;
`ONTOLOGY_GAP` phải có ADR và bằng chứng retrieval trước khi mở ontology. Không
thêm mention, co-occurrence hoặc similarity edge chỉ để đưa isolate về 0.

## Hệ quả

- Số API call tăng nhưng mỗi call nhỏ, có coverage kiểm chứng và resume được.
- Số entity có thể tăng hoặc giảm so với v3; topology không phải tiêu chí duy nhất.
- Điều kiện thành công là `unclassifiedIsolateCount = 0`, không phải tổng isolate
  bằng 0.
- Mọi thay đổi entity hoặc relation buộc mapping v4 được rebuild; không được dùng
  mapping v3 với Graph v4.

## Phương án không chọn

### Chỉ tăng trần từ 8 lên 16/32

Vẫn cho phép bỏ sót target, không chứng minh completeness và lỗi sẽ lặp lại ở Điều
dài hơn.

### Chỉ vá 73 context đã chạm trần

Context không chạm trần vẫn có thể bỏ sót entity. Không đủ để tuyên bố coverage
trong khóa luận.

### Ép mọi isolate có một cạnh

Làm đẹp topology nhưng tạo false positive, làm giảm precision và khả năng giải
thích pháp lý.
