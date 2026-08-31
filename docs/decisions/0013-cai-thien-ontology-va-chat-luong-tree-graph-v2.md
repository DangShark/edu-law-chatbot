# ADR-0013: Cải thiện ontology và chất lượng Tree–Graph v2

## Trạng thái

Đã chấp thuận. ADR này bổ sung ADR-0007 và ADR-0011, đồng thời thay thế phần
giới hạn **năm relation** của ADR-0003/ADR-0010 bằng ontology sáu relation cho
Graph v2. Quyết định về corpus, cấu trúc Tree, nguyên tắc LLM chỉ tạo candidate,
grounding và review gate vẫn giữ nguyên.

## Ngày

2026-08-27

## Bối cảnh

Quality audit tái lập trên các artifact v1 xác nhận Clean Tree có 1.513 node,
đúng ba component văn bản và không có orphan, cycle hoặc isolate. Clean Graph có
854 entity/869 relation, mapping và manifest toàn vẹn, nhưng có 111 entity degree
0. Khi loại cạnh cấu trúc `MAPPED_TO`, 565 entity không còn cạnh ngữ nghĩa và 454
entity chỉ nối với graph qua `MAPPED_TO`. Resolver cũng có 248 phrase
canonical/alias cùng trỏ tới nhiều entity.

Nguyên nhân chính không nằm ở Tree. Ontology v1 chỉ có `DEFINED_IN` để nối
`LEGAL_CONCEPT` với quy định, trong khi phần lớn điều khoản đặt ra quyền, nghĩa vụ,
điều kiện, ngưỡng, thủ tục, thời hạn, cách tính hoặc hệ quả pháp lý mà không trực
tiếp định nghĩa thuật ngữ. Dùng thêm cạnh mention, co-occurrence hoặc similarity
chỉ làm graph có vẻ hội tụ hơn nhưng không tạo ra ngữ nghĩa pháp lý đáng tin cậy.

## Quyết định

### 1. Giữ nguyên Tree và bốn loại entity

- Clean Tree tiếp tục là forest ba root và chỉ lưu cạnh vật lý `CONTAINS` theo
  ADR-0003. Không sửa nội dung hoặc hierarchy chỉ để tăng connectivity.
- Graph v2 vẫn chỉ có `DOCUMENT`, `PROVISION`, `LEGAL_CONCEPT` và
  `COHORT_PERIOD`. Không thêm `ORGANIZATION` trong phạm vi này.

### 2. Bổ sung relation ngữ nghĩa `REGULATES`

Graph v2 có sáu relation vật lý:

| Relation | Source | Target | Lớp | Dùng mở rộng retrieval |
|---|---|---|---|---|
| `MAPPED_TO` | `PROVISION` | `DOCUMENT` | Structural | Không, chỉ xác định ownership/filter |
| `DEFINED_IN` | `LEGAL_CONCEPT` | `PROVISION` | Semantic | Có |
| `REFERS_TO` | `PROVISION` | `PROVISION` | Semantic | Có |
| `APPLIES_TO` | `PROVISION` | `COHORT_PERIOD` | Semantic | Có |
| `SUPERSEDES` | `DOCUMENT` | `DOCUMENT` | Semantic | Có |
| `REGULATES` | `PROVISION` | `LEGAL_CONCEPT` | Semantic | Có |

`REGULATES` chỉ hợp lệ khi evidence nguyên văn trực tiếp cho thấy provision đặt
ra quyền, nghĩa vụ, điều kiện, ngưỡng, thủ tục, thời hạn, cách tính hoặc hệ quả
pháp lý đối với concept đích. Không suy relation chỉ vì cùng xuất hiện, cùng chủ đề,
gần embedding hoặc có tên gần giống. `DEFINED_IN` vẫn giữ nghĩa nghiêm ngặt là
định nghĩa/giải thích trực tiếp; không dùng nó thay cho `REGULATES`.

Toàn bộ candidate của cả sáu relation trong lượt v2 phải do LLM tạo từ canonical
entity set. Rule chỉ kiểm schema, endpoint, evidence và policy; rule không tự tạo
hoặc vá cạnh còn thiếu.

### 3. Phân lớp connectivity và provenance

- **Full/physical view** gồm sáu relation vật lý đã publish.
- **Semantic view** chỉ gồm `DEFINED_IN`, `REFERS_TO`, `APPLIES_TO`,
  `SUPERSEDES`, `REGULATES`; loại `MAPPED_TO`.
- **Grounding view** bổ sung liên kết ảo `SUPPORTED_BY` suy xác định từ
  `entity-tree-mapping.json`. `SUPPORTED_BY` không được ghi vào danh sách relation
  pháp lý, không được LLM trích xuất, không dùng cho semantic traversal và không
  tính vào semantic component/degree/convergence.

Traversal v2 mặc định chỉ mở rộng qua năm relation ngữ nghĩa. `MAPPED_TO` được
dùng cho ownership, filter, mapping và trace, không làm cầu nối mở rộng giữa các
entity. Mọi graph hit cuối cùng vẫn phải ánh xạ về canonical Tree evidence.

### 4. Canonical entity, redirect và alias an toàn

- Entity thực sự đồng nghĩa được hợp nhất vào **một entity ID đã tồn tại**; không
  tạo ID canonical mới nếu không cần thiết và không dùng cạnh `SAME_AS` để che
  duplicate.
- Mỗi merge phải lưu redirect `sourceEntityId → targetEntityId`, reason, evidence,
  model/prompt provenance, review status và hash nguồn. Redirect không phải relation
  traversal.
- Không merge provision khác văn bản/thế hệ chỉ vì cùng label hoặc text gần giống.
- Alias mơ hồ được giữ để báo ambiguity hoặc bị suppress theo quyết định đã review;
  resolver không được chọn một entity chỉ do thứ tự hoặc entity ID.

### 5. Phân loại entity không có cạnh ngữ nghĩa

Entity active sau publish mang một trong hai trạng thái:

- `SEMANTIC_CONNECTED`: có ít nhất một relation trong semantic view;
- `RETRIEVAL_ONLY`: chưa có relation ngữ nghĩa hợp lệ nhưng vẫn có evidence/mapping
  hữu ích để resolve trực tiếp về Tree.

`RETRIEVAL_ONLY` là trạng thái tham gia retrieval, không phải entity type và không
phải relation. Seed loại này chỉ trả evidence Tree trực tiếp, không mở rộng qua
`MAPPED_TO`. Candidate đã hợp nhất hoặc bị loại được ghi lần lượt là `MERGED` hoặc
`REJECTED` trong disposition/redirect/unresolved artifact, không tồn tại như active
node trong Clean Graph v2.

### 6. Publication và quality gate

- LLM vòng một chỉ tạo candidate; LLM vòng hai chỉ tạo review proposal; reviewer
  proxy xác nhận quyết định cuối theo ADR-0007/ADR-0011.
- Graph v2 phải không có dangling endpoint/self-loop, mapping phủ 100% active entity
  và relation, redirect không cycle/dangling, và mọi entity không kết nối ngữ nghĩa
  phải có classification/reason.
- Precision review phân tầng của `REGULATES` phải đạt tối thiểu 95% trước publish.
- Report phải tách Tree integrity, full connectivity, semantic connectivity và
  grounding coverage. Không dùng `MAPPED_TO`, `SUPPORTED_BY`, mention,
  co-occurrence hoặc similarity edge để làm đẹp semantic metrics.

### 7. Hiệu lực của Checkpoint R2

R2-v1 vẫn là baseline lịch sử hợp lệ cho Graph v1, nhưng **đã bị vô hiệu làm
configuration lock cho benchmark** từ khi schema/implementation Graph v2 được đưa
vào repository. Việc publish artifact Graph/mapping/redirect/config v2 tiếp tục làm
thay đổi các hash hành vi đã khóa. T30I phải chạy paired pilot v1–v2, review và khóa
R2-v2 trước T15–T18. Benchmark test không được dùng để tune Graph v2.

## Các phương án đã cân nhắc

### Thêm `MENTIONED_IN` hoặc co-occurrence edge

- Ưu điểm: giảm nhanh số isolate và tăng kích thước giant component.
- Nhược điểm: tín hiệu yếu, fan-out lớn và dễ tạo đường retrieval không có ý nghĩa
  pháp lý.
- Không chọn: tối ưu topology thay vì độ đúng evidence/citation.

### Xóa mọi entity cô lập

- Ưu điểm: graph nhỏ và nhìn hội tụ hơn.
- Nhược điểm: làm mất concept/provision vẫn hữu ích cho entity resolution và direct
  Tree retrieval.
- Không chọn: dùng `RETRIEVAL_ONLY` để giữ giá trị mà không giả tạo semantic edge.

### Dùng cạnh `SAME_AS` thay cho merge

- Ưu điểm: giữ nguyên mọi entity ID.
- Nhược điểm: duplicate và alias ambiguity vẫn tồn tại trong resolver/traversal.
- Không chọn: canonical redirect rõ ràng và dễ audit hơn.

## Hệ quả

- T30A tạo baseline chất lượng hash-bound trước mọi thay đổi.
- T30C–T30F cần thêm một lượt entity-resolution và extraction/review sáu relation,
  làm tăng chi phí API nhưng giữ phương pháp LLM thống nhất của khóa luận.
- Traversal, resolver, visualization và R2 lock phải có phiên bản v2; v1 được giữ để
  so sánh, không bị ghi đè.
- Tree chỉ được rebuild khi phát hiện lỗi evidence thật và có quyết định review riêng.
