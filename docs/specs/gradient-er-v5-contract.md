# Contract T61A: đầu vào và chính sách Gradient ER v5

Ngày lập contract 10/09/2026, theo ADR-0023. Graph v5 đã xuất artifact sạch
13/09/2026; trạng thái paired development và giới hạn duyệt xem
`docs/status/current.md`. Module mới có marker `BOOKRAG_V5_EXPERIMENT`.

## Đầu vào độc lập trước ER

- Đầu vào là `RAW_EXTRACTION`, không phải graph/canonical catalog cũ. Đúng ba
  document, hash của `clean-tree-v1-1.json`, không sửa nguồn hoặc tự đổi hash để
  nhận dữ liệu cũ. Mọi node Tree là target: node không cần entity/relation vẫn
  phải có disposition rõ, không bị bỏ khỏi mẫu số coverage.
- Một source unit cho mỗi node, theo thứ tự document/node đã lưu trong Tree.
  Unit ghi context ID, hash response extraction, entity mentions và relation
  mentions. Thứ tự mention trong response được giữ; không sort theo tên/ID.
- Mention ID do pipeline cấp theo context và ordinal, không phải canonical ID
  tạo bằng tên entity. Cùng tên ở hai nơi vẫn giữ hai mention trước ER.
- Entity có type thuộc ontology, tên, description do LLM sinh, confidence và
  exact quote ở origin node. Không lấy alias hoặc quote cũ giả làm description.
  Source unit có thể không có entity nhưng cần lý do `NO_ENTITY_REQUIRED`.
- Relation có ID riêng, type, hai mention endpoint và quote ở origin node.
  Endpoint được kiểm trên toàn tập raw mention, cho phép tham chiếu chéo node;
  endpoint không tồn tại, sai type hoặc cross-document không hợp lệ phải lỗi.
  Không suy cạnh từ đồng xuất hiện. Không có relation cần `NO_RELATION_REQUIRED`.
- Chỉ artifact đủ coverage, không duplicate, không failure và đúng hash mới
  được validate để vào ER. Description/evidence vẫn là dữ liệu không tin cậy;
  kiểm schema/quote không chứng minh entailment hoặc cấp approval.

## Policy bám code tác giả và các thích nghi được công khai

Nguồn code cố định trong ADR-0023. Các nhánh dưới đây thay mô tả direct-merge
singleton trong plan cũ, theo yêu cầu ưu tiên code tác giả:

| Chi tiết | Contract v5 |
|---|---|
| Nearest candidates | top-k 10; cosine distance `1 - cosine_similarity` |
| Distance gate | min distance > 0.2 thì NEW; không tự lọc từng candidate bằng 0.2 |
| Score floor | max normalized rerank score < 0.5 thì NEW |
| Gradient | minimum prefix 1; thêm khi current >= previous × 0.6; previous cập nhật |
| Chọn hết | NEW; sửa lỗi so sánh int/list, có regression test T61B |
| Prefix không rỗng sau điểm cắt | LLM chọn, kể cả chỉ có một candidate; explicit no-match→NEW |
| Exact name/type và redirect alias | shortcut trước similarity; kiểm ambiguity và identity scope |
| Khởi động | source-unit bắt đầu khi document index có <=10 entity: giữ nhánh bootstrap |
| Entity mới trong cùng unit | chưa đưa vào vector candidate pool cho tới hết unit |

Thích nghi ontology pháp luật: partition theo document; candidate/shortcut phải
cùng type. DOCUMENT có identity theo document root; PROVISION chỉ merge khi cùng
origin node (không gộp hai Điều/Khoản khác nhau); LEGAL_CONCEPT/COHORT_PERIOD có
thể merge trong document. Không thêm UNKNOWN entity ngoài ontology. Relation
SUPERSEDES có thể nối hai document; các relation còn lại không cross-document.
ID mention/canonical có thể thay nhưng quote và origin node không được thay.
LLM error/invalid choice không là no-match; checkpoint failure và dừng publish.
Không sao chép hành vi xóa VDB cũ của code tác giả.

## Model/score boundary

Các thích nghi được triển khai tại T61B/C ngày 09–10/09:

- Canonical ID ổn định theo mention đầu tiên; tên đổi vẫn giữ ID. Redirect là
  mention→survivor trực tiếp, không tạo chain. Confidence merge lấy min; evidence
  union theo cặp node/quote, description gốc giữ thứ tự, không sửa nguồn.
- Selection và đề xuất tên canonical dùng cùng một JSON call; code tác giả gọi
  chọn rồi đặt tên riêng. Quy tắc candidate/gradient/NEW không thay; đây không
  phải tái lập số request của tác giả.
- Nếu tên đề xuất va chạm entity thứ ba, dừng để review, không tự hút entity thứ
  ba vào merge như code tác giả. Không nâng proposal thành APPROVED.
- Local runtime dùng CPU float32, batch 4, 4 threads; embedding khóa max 2.048
  token, pair reranking giữ max 512 token. Dùng raw single logit, không thêm
  instruction dành cho model instruction-tuned khác. Dimension tự nhiên 1024,
  không cắt xuống 256; phải qua smoke thật trước full ER. Model weights chỉ
  safetensors, không remote code, revision cố định.
- Extraction prompt v2 chặn dùng LEGAL_CONCEPT để biểu diễn mã văn bản ngoài
  corpus. Mỗi legal node/root có anchor e0 được LLM trích xuất tường minh; không
  tạo anchor giả sau response. Quote xuống dòng vẫn phải nguyên văn.
- Live FPT được người thực hiện cho phép; journal ba attempt, tối đa 10.000
  request mỗi invocation. Đủ raw coverage mới được vào full ER. Lượt sửa lỗi
  phải có journal riêng, không thay byte response cũ hay hạ chuẩn quote.

- Các lần chạy mới dùng `AITeamVN/Vietnamese_Embedding` revision
  `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, output 1.024 chiều,
  L2-normalized, không prefix/không projection. Graph v5 đã publish giữ
  provenance embedding cũ trong manifest; thay contract không tự rebuild/publish.
- Vietnamese_Reranker revision `f536976248403314225d7fdfdbc87f0e9516a54e` dùng
  XLMRobertaForSequenceClassification, một output label. Adapter dự kiến dùng
  `sigmoid(raw_logit)` một lần, lưu cả raw/normalized score; higher=closer.
  Đây là score liên quan, không là xác suất đồng nhất đã hiệu chuẩn. Không dùng
  softmax giữa candidate hoặc min-max mỗi batch vì sẽ đổi gradient theo tập.
- Các ngưỡng là cấu hình khởi đầu theo code, không phải kết quả tối ưu hay bằng
  chứng chất lượng với model thay thế. Smoke development và review còn bắt buộc;
  mọi thay đổi phải version/hash, không tune trên held-out.
- `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua API chính thức của DeepSeek cho
  extraction/selection; không gọi API trong T61A.

Nguồn model: https://huggingface.co/AITeamVN/Vietnamese_Reranker (Usage trả logit),
https://huggingface.co/BAAI/bge-reranker-v2-m3 (sigmoid mapping),
https://huggingface.co/AITeamVN/Vietnamese_Embedding.

## Verification và giới hạn

Test offline contract: full coverage, tree hash, origin quote/node, order,
duplicate mention/context/relation ID, canonical input, endpoint/type và review.
Report T61A phải phân biệt kiểm nguồn cũ với validation raw input mới. Nếu nguồn
cũ không đủ, ghi `REEXTRACTION_REQUIRED`, không tạo raw input giả hoặc xuất hai
JSON clean graph/mapping. T61B có thể dùng fixture sau khi contract đạt; T61C
phải tạo raw source mới đủ coverage trước full ER.
