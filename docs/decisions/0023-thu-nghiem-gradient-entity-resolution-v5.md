# ADR-0023: Thử nghiệm Gradient-based Entity Resolution cho Graph v5

## Trạng thái

Đã chốt lựa chọn model và quy tắc gradient ngày 08/09/2026. Ngày 09/09, T61A
có contract/validator/audit, T61B có score/gradient selection offline. Cập nhật
13/09: full extraction/ER và review proxy đã xuất Graph v5 `PUBLISHED_CLEAN`,
nhưng paired development `REVIEW_REQUIRED` do 5 hồi quy Recall@5 so với v4.2
matched. Vì vậy **chưa thay thế baseline v4.2 hoặc phê duyệt R2/gold**; xem
`docs/status/current.md` để biết artifact và verification hiện hành.

## Nguồn đối chiếu

- Paper: https://arxiv.org/pdf/2512.03413, Algorithm 1 và mục 4.3–4.4.
- Code tác giả, revision `5ddf9eb4b4806cddf3c2a98e195f72866b1ab694`:
  https://github.com/sam234990/BookRAG/blob/5ddf9eb4b4806cddf3c2a98e195f72866b1ab694/Core/pipelines/kg_refiner.py

Algorithm 1 dùng `current > previous / g`, trong khi code dùng
`current >= previous * g`. Với điểm dương giảm dần và `g = 0.6`, hai biểu thức
không tương đương. Code còn so sánh `len(sel_entities)` với một list ở dòng 452;
điều này không thực hiện nhánh “chọn hết thì tạo mới” được mô tả trong paper.

Quyết định đã chốt: bám code tác giả, dùng `current >= previous * g`, `g = 0.6`;
`previous` là điểm của candidate được chọn ngay trước đó, không phải luôn là
điểm top-1. Sửa lỗi so sánh thành `len(sel_entities) == len(ranked_results)`:
chọn hết candidate thì tạo entity mới. Đánh dấu rõ bug fix này trong code/test
và liên kết ADR, không tuyên bố sao chép nguyên xi. Tên phương pháp là
`BOOKRAG_INSPIRED_GRADIENT_ER`.

## Bộ model đã chốt

| Vai trò trong dựng graph v5 | Model |
|---|---|
| Embedding entity để tìm candidate | `namnguyenba2003/Vietnamese_Law_Embedding_finetuned_v3_256dims` |
| Rerank candidate trước gradient selection | `AITeamVN/Vietnamese_Reranker` |
| Extraction và LLM selection | `DeepSeek-V4-Flash` qua FPT Marketplace |

Lựa chọn reranker này thay đề xuất Qwen3-Reranker-0.6B; GLM-5.2 không được dùng
trong cấu hình đã chốt. Không tự fallback sang model khác khi lỗi. Bộ model chỉ
áp dụng cho dựng graph/ER v5, không đổi embedding/reranker/LLM query-time của
baseline. Vì khác bộ model paper, đây là thử nghiệm lấy cảm hứng từ BookRAG.

## Ranh giới đề xuất

- Giữ clean Tree v1.1, ba logical document và ontology bốn entity/sáu relation.
- V5 là experiment riêng; không sửa graph, mapping, index hoặc config matched
  v4.2. Không thay mô hình query-time hoặc nhánh QLoRA trong ADR-0020.
- Không lấy clean Graph v4.2 làm đầu vào trước ER: identity đã được hợp nhất.
  `entity-identity-source-v4.json` cũng chứa base canonical đã qua xử lý.
- Kiểm tra khả năng phục hồi các mention/subgraph trước ER từ extraction report.
  Nếu thiếu lineage hoặc coverage, cần một lượt extraction riêng; không tự tách
  canonical entity bằng suy đoán hoặc nhân bản quan hệ cũ.
- Paper xử lý từng document; đề xuất partition theo logical document và kiểm
  cùng entity type. Các bảo vệ identity cho DOCUMENT/PROVISION phải được đặc tả
  riêng để không gộp hai điều khoản khác nhau chỉ vì có tên gần nhau.
- GT-link lấy từ origin node được ghi lúc extraction; merge hợp nhất provenance
  có kiểm chứng. Không dùng similarity để tự tạo evidence, không biến GT-link
  thành relation pháp lý `MAPPED_TO`.
- Relation endpoint phải truy được qua mention-to-canonical redirect. Relation
  v4 không có lineage đủ để đảo ngược thì phải trích xuất lại, không vá bằng rule.
- Merge tự động chỉ là proposal. Final review/quote/endpoint/hash/ownership gates
  hiện hành vẫn bắt buộc trước khi xuất artifact mang tên `clean-graph-v5.json`.
- LLM lỗi/schema sai không được biến thành quyết định NEW hợp lệ; giữ failure
  và chặn hoàn tất. Không nâng trạng thái assistant review thành human review.

## Preflight còn phải thực hiện

Máy đã kiểm tra có RTX 2050 4 GB VRAM. Dự kiến chạy embedding/reranker local và
LLM qua FPT API; device, dtype, batch size và giới hạn context phải được smoke
test, không bảo đảm vừa VRAM trước kiểm tra. Có thể bố trí embedding trên CPU;
không tự thay model vì thiếu bộ nhớ.

- Đọc model config/card, khóa revision của hai model Hugging Face và model ID
  FPT thực tế. Không suy chiều vector từ hậu tố `256dims`: kiểm output thật,
  khóa truncation/normalization và dimension trong config/index manifest.
- Kiểm cách tính score của Vietnamese_Reranker (logit hay score đã biến đổi),
  hướng xếp hạng và miền giá trị. Không áp ngưỡng xác suất lên raw logit; mọi
  biến đổi điểm phải được ghi rõ và test trước gradient selection.
- Đối chiếu phần còn lại của code tác giả: exact-name/type shortcut, top-k,
  minimum candidates và các ngưỡng distance/score. Đây chưa là thông số đã khóa
  cho model thay thế; không âm thầm bỏ hoặc chuyển nguyên ngưỡng sang miền điểm
  khác. Mọi khác biệt phải ghi vào contract T61A trước full run.
- Kiểm cấu hình FPT tại runtime, không đọc/in/log key hoặc nội dung `.env`.
  Khóa timeout/retry/concurrency và ngân sách trước full run; live run cần
  explicit opt-in. Việc chốt model không phải yêu cầu gọi API trong lượt sửa plan.

Ngày 09–10/09, người thực hiện đã cho phép gọi API FPT không hạn mức ngân sách
cho lượt v5. Đã thêm optional dependency `graph-v5`, tải model theo revision và
chạy extraction smoke/full có journal. Giới hạn retry/call vẫn khóa trong config;
quyền gọi API không phải approval ngữ nghĩa/publication. Chi tiết thích nghi về
ID ổn định, selection/tên trong một call và rename collision ở contract T61A.

## Kế hoạch và verification

Kết quả T61A: `data/reports/graph-v5-input-audit.json` khóa hash Tree v1.1,
entity-full-v4 và relation-full-v4-workload-aware-sequential. Cần re-extract đủ
1.513 node: nguồn entity phụ thuộc canonical, 1.058 occurrence thiếu description,
919 disposition COVERED_BY_EXISTING_ENTITY; 2.729 relation occurrence dùng
canonical endpoint, cả hai report gắn Tree cũ. Quote entity hiện vẫn khớp v1.1
(0 mismatch) nhưng không đủ chứng minh raw identity/coverage; không rebind hash.
T61A đã kiểm 19 focused test/full suite 335 pass, lint/type check đạt; không gọi
model. Lát B1 có 18 test selection, chưa thay thế T61B toàn bộ. Verification
cuối T61A+B1: 353 tests pass, Ruff ba package và mypy 84 source file đạt.

T61A ngày 09/09/2026 cụ thể hóa tại
`docs/specs/gradient-er-v5-contract.md`. Đối chiếu code cho thấy singleton sau
gradient cũng qua LLM selection (không direct merge như pseudocode paper);
giữ bootstrap <=10 và không đưa entity mới của cùng source unit vào candidate
VDB trước khi kết thúc unit. Plan cũ được sửa theo ưu tiên code tác giả đã chốt.
Score adapter cho Vietnamese_Reranker dùng sigmoid logit, không coi là xác suất
đồng nhất. Bảo vệ document/type/provision và các ngưỡng được ghi rõ trong contract.

Theo T61A–T61E trong `tasks/todo.md` và mục Graph v5 trong `tasks/plan.md`.
Mỗi lát có test offline; publication chỉ hoàn thành khi có đủ artifact thật,
manifest hash-bound, review và kiểm chứng. Không tạo file graph rỗng hoặc bản
sao đổi tên để minh họa tiến độ.

## Correction cho false positive đã biết trong mẫu REGULATES

Ngưỡng precision phân tầng 95% là gate thống kê, không phải giấy phép giữ lại cạnh đã
được reviewer chấm sai. Với Graph v5, publisher lấy các judgment `isCorrect=false`
từ report precision đã khóa hash, chỉ chấp nhận ID của `REGULATES` hiện diện trong
graph nguồn cuối, rồi loại đúng các cạnh đó khỏi Graph và Mapping xuất bản. Entity
participation được tính lại; unresolved report thêm từng cạnh bị loại với lý do
review; manifest ghi `precisionRejectedRelationIds` và vẫn giữ hash graph/mapping
nguồn trước correction. Ownership, isolate và các artifact nguồn vẫn bất biến.
Publisher phải đọc lại judgment set gốc và xác nhận SHA-256, reviewer, sample hash
và từng judgment khớp report; report rời khỏi nguồn review không được publish.

Không dùng correction để tự sinh cạnh thay thế hoặc thay đổi judgment. Nếu report
precision không đạt 95%, publication vẫn fail closed; nếu một ID sai/không có trong
graph cuối, publication cũng fail closed. Quy tắc này tách rõ ước lượng chất lượng
trên mẫu với việc sửa các lỗi cụ thể đã biết.
