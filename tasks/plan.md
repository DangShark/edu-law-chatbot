# Kế hoạch triển khai: Adaptive Legal Tree–Graph RAG

## Kiểm soát tài liệu

| Trường | Giá trị |
|---|---|
| Trạng thái | Đã được người thực hiện duyệt |
| Tên đề tài | Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng |
| Đặc tả | `docs/specs/adaptive-legal-tree-graph-rag-spec.md` v0.15.0 |
| Ngày cập nhật | 2026-08-31 |
| Thời gian | 16 tuần, khoảng 32 ngày làm việc |
| Task chi tiết | `tasks/todo.md` |
| Đề xuất đang chờ duyệt | Checkpoint R2-v2 trước khi biên soạn benchmark |

## Tổng quan

“Truy vấn” trong đề tài gồm cả truy xuất đúng tài liệu/đoạn bằng chứng và trả lời
hỏi–đáp dựa trên bằng chứng đó. Corpus chỉ có ba quy chế 3079/2010, 5115/2014 và
3626/2022.

Phương pháp RAG thích ứng giữ nguyên thiết kế đã thống nhất:

```text
Clarification
    → Routing
        → STANDARD_RAG
        → HIERARCHICAL_RAG (Legal Tree–Graph)
        → GENERAL_LLM
    → Grounded Answer & Citation Verification cho hai nhánh RAG
```

Dự án đồng thời fine-tune Qwen 3.5 Base 2B, 4B và 9B bằng QLoRA để đánh giá
offline. Demo dùng LLM API, không phụ thuộc checkpoint fine-tune.

## Nguyên tắc

- Dữ liệu sạch, provenance và citation canonical là nền tảng không được cắt.
- Standard và Hierarchical RAG dùng cùng clean corpus/content representation.
- Entity/relationship retrieval luôn ánh xạ về tree node cung cấp evidence.
- Workflow có typed state, edge rõ và repair tối đa một lần.
- General LLM chỉ cho câu rõ ràng ngoài miền, không retrieval/citation ĐHQGHN.
- Câu trong phạm vi thiếu evidence phải abstain, không chuyển General LLM.
- Development set dùng để tune; benchmark test khoảng 150 câu chỉ dùng đánh giá.
- Chỉ evaluation contract và development set 20–30 câu đi trước retrieval; benchmark
  đầy đủ được biên soạn sau R2, khi Standard/Hierarchical config đã khóa.
- Thí nghiệm retrieval và thí nghiệm model tách nhau để quy nguyên nhân.
- Mỗi task hoàn thành trong một phiên tập trung và chạm tối đa khoảng năm file.

## Quyết định kiến trúc

1. **Corpus khóa:** đúng ba canonical document; text 3626 chỉ hỗ trợ extraction.
2. **Cây phân cấp:** Document→DocumentPart→Chapter→Section→Article→Clause→Point,
   chỉ lưu cạnh `CONTAINS`; toán tử parent/children/siblings được suy ra.
3. **Entity graph giới hạn:** bốn entity và sáu relation theo ADR-0013,
   JSON/NetworkX, không Neo4j trong MVP.
4. **Standard RAG:** dense + lexical retrieval, RRF/fusion và optional reranker.
5. **Hierarchical RAG:** entity graph traversal, entity–tree mapping, tree expansion
   và hợp nhất candidate trước final rerank.
6. **Adaptive workflow:** Clarification và Router chọn ba nhánh có giới hạn.
7. **Grounded verifier:** claim/citation/evidence/applicability; repair một lần.
8. **General LLM tách biệt:** answer mode/notice riêng, citations rỗng.
9. **QLoRA offline:** 2B/4B/9B Base/SFT trên fixed evidence context.
10. **Demo API:** provider adapter có validation; checkpoint SFT không là dependency.
11. **Benchmark test-only:** khóa bằng hash và kiểm leakage.
12. **Kết quả âm hợp lệ:** không đổi benchmark/rubric để che kết quả.
13. **Thứ tự thực hiện:** T12 → T19 → T13–T14 → T20–T23 → T24–T30
    → T30A–T30N → phê duyệt R2-v2 → T15–T18. Benchmark chưa được biên soạn;
    Graph v4 final chỉ được đánh giá/tune bằng development set trước phê duyệt.
14. **LLM extraction graph:** toàn bộ candidate entity/relation ở T25–T26 do LLM
    sinh; deterministic validator và human-review gate vẫn bắt buộc theo ADR-0007.
15. **Graph review/publish:** LLM vòng hai chỉ đề xuất; final decision và override
    được reviewer proxy xác nhận, khóa bằng hash. Chỉ candidate `APPROVED` với
    evidence/endpoint hợp lệ được publish theo ADR-0011.
16. **Tổ chức source:** `rag_engine` là modular monolith theo capability; Graph v4.1
    là implementation canonical, còn phiên bản cũ chỉ được giữ ở artifact/config và
    Git history theo ADR-0018.

## Sơ đồ phụ thuộc

```text
T01–T04  Phạm vi, repo, baseline pipeline
    │
    ▼
T05–T12  Ba PDF → clean nodes → hierarchy tree → quality gate
    │
    ▼
T19       Retrieval contracts
    │
    ▼
T13–T14   Evaluation contract + development set 20–30 câu
    │
    ├──────────────────────────────► T39–T44 QLoRA/SFT branch
    ▼
T20–T23   Standard RAG + source resolver
    │
    ▼
T24–T30   Entity graph + mapping + Hierarchical RAG
    │
    ▼
T30A–T30N Graph-quality v4.1 + khóa kỹ thuật R2-v2 (xong, chờ phê duyệt)
    │
    ├──────────────► T15–T18 Benchmark khoảng 150 câu + lock B1
    ▼
T31–T38   Provider + Clarification + Routing + verifier
    │
    ▼
T45–T49   API + web + browser E2E
    │
    └──────────────┬──────────────────────────┐
                   ▼                          ▼
        Locked benchmark + runtime    Qwen Base/SFT artifacts
                   └──────────┬───────────────┘
                              ▼
                           T50–T55
                           Experiments + thesis + defense
```

## Lát cắt dọc

### A — Một văn bản từ PDF tới evidence

Canonical PDF đi qua extraction, normalization, segmentation và tree validation;
một clean node mở được đúng trang nguồn và có thể được index/retrieve.

### B — Một câu hỏi Standard RAG có citation

Dense/lexical candidate được fusion/rerank, trả `Evidence`, sinh answer và citation
có thể mở source detail mà chưa cần graph/workflow đầy đủ.

### C — Một câu hỏi Hierarchical Tree–Graph

Query entity → graph traversal → entity–tree mapping → tree expansion → hybrid
candidate → rerank. Mọi evidence cuối có trace giải thích được.

### D — Một workflow thích ứng hoàn chỉnh

Clarification/Router chọn Standard, Hierarchical hoặc General; grounded verifier
chỉ xử lý hai nhánh RAG và abstain khi evidence không đủ.

### E — Một so sánh model cố định evidence

Cùng một evidence context được đưa cho Qwen 2B/4B/9B Base và SFT; kết quả ghi
manifest/hash/compute và không phụ thuộc retrieval khác nhau.

### F — Demo và báo cáo

API/web dùng chính workflow đã đánh giá; báo cáo tái lập ba thí nghiệm retrieval,
model và end-to-end.

## Giai đoạn và checkpoint

### Giai đoạn 0 — Phạm vi và nền tảng (`T01–T04`)

- Đồng bộ intent/spec/ADR/plan theo tên đề tài nhưng giữ phương pháp cũ.
- Dọn repo/README/AGENTS và ghi baseline pipeline hiện có.

**Checkpoint F0:** tài liệu thống nhất, code/test có checkpoint Git, pipeline hiện
tại có test/lint/typecheck xanh và không lộ secret.

### Giai đoạn 1 — Corpus sạch và hierarchy tree (`T05–T12`)

- Clean schema/golden fixture, inventory và extraction/VLM.
- Normalization, segmentation, stable ID và deterministic validation.
- Qwen text LLM phát hiện ca đáng ngờ sau candidate Tree; finding có bằng chứng được
  human review trước quality gate/publish.
- Sinh `review-suggestions.json` bằng một lượt adjudication độc lập để gom bằng
  chứng, gợi ý quyết định và hàng đợi rủi ro; artifact này không có quyền sửa
  `human-review.json` hoặc mở quality gate.
- Publish clean dataset và tree artifact có quality gate.

**Checkpoint F1:** đúng ba document, 3626 không duplicate, không pending/failed,
mọi node/tree path truy vết được tới canonical page.

### Giai đoạn 2A — Retrieval contract (`T19`)

- Khóa `RetrievalRequest`, `Evidence`, trace và `Retriever` protocol dùng chung
  cho Standard/Hierarchical mà chưa phụ thuộc backend.

**Checkpoint C1:** fake Standard/Hierarchical retriever cùng đạt contract tests và
public types qua mypy strict.

### Giai đoạn 2B — Evaluation contract và development set (`T13–T14`)

- Benchmark schema, sampling/rubric, leakage validator và development set nhỏ
  khoảng 20–30 câu.
- Chưa biên soạn hoặc chạy benchmark test khoảng 150 câu ở giai đoạn này.

**Checkpoint D1:** development set được review, đủ nhóm route/evidence cần cho
pilot và được tách khỏi benchmark/SFT.

### Giai đoạn 2C — Standard RAG (`T20–T23`)

- Retrieval contracts, pilot embedding/reranker, index idempotent.
- Dense+lexical/RRF baseline và source resolver.

**Checkpoint R1:** direct cases lấy đúng node top-k và citation/source detail phân
giải được; Standard config được khóa làm đối chứng.

### Giai đoạn 3 — Entity graph và Hierarchical RAG (`T24–T30`)

- T24–T30 đã hoàn tất và khóa theo ADR-0012: clean graph/mapping đi qua bounded
  traversal, Tree expansion, hybrid fusion và final rerank có trace.
- Paired pilot development đạt Hierarchical Recall@5 `1,0000` so với Standard
  `0,7708`; review mẫu đã chấp nhận, benchmark chưa được dùng để tune.

**Checkpoint R2 — đạt:** mọi hierarchical evidence có supporting tree node và trace;
hop/node limit được thực thi; lỗi pilot được phân tích và config/hash đã khóa.

### Giai đoạn 3A — Cải thiện chất lượng Tree–Graph v4.1 (`T30A–T30N`, hoàn tất kỹ thuật)

Audit read-only ngày 27/08/2026 xác nhận Clean Tree có 1.513 node thuộc đúng ba
component văn bản, không orphan, cycle, node cô lập hoặc mapping dangling. Vì vậy
không rebuild/sửa nội dung Tree nếu không xuất hiện lỗi evidence mới; Tree chỉ cần
quality gate tái lập và lớp provenance để trực quan hóa.

Điểm cần cải thiện nằm ở Entity Graph và entity resolution:

- 111/854 entity có degree 0, gồm 106 `LEGAL_CONCEPT` và 5 `PROVISION`;
- khi bỏ `MAPPED_TO`, 565 entity không có cạnh ngữ nghĩa; 454 `PROVISION` chỉ có
  kết nối cấu trúc tới `DOCUMENT`;
- 106/220 `LEGAL_CONCEPT` chưa có `DEFINED_IN`, trong khi nhiều điều khoản đang
  quy định quyền/nghĩa vụ/điều kiện về khái niệm chứ không định nghĩa khái niệm;
- có 248 phrase canonical/alias trỏ tới nhiều entity trong resolver hiện tại,
  gồm 40 phrase trỏ tới nhiều `LEGAL_CONCEPT`; tie hiện có thể phụ thuộc entity ID;
- sáu `PROVISION` không có `MAPPED_TO`: hai provision thật bị extraction bỏ sót,
  một provision có candidate evidence sai và ba entity là nhắc tới document cũ
  nhưng bị phân loại thành `PROVISION`.

Hướng v2 đề xuất:

1. Giữ `DEFINED_IN` nghiêm ngặt và bổ sung `REGULATES` theo hướng
   `PROVISION → LEGAL_CONCEPT` chỉ khi evidence trực tiếp đặt ra quyền, nghĩa vụ,
   điều kiện, ngưỡng, thủ tục, thời hạn, cách tính hoặc hệ quả pháp lý.
2. Dùng LLM tạo toàn bộ candidate semantic relation v2; rule chỉ validate. Review
   LLM vòng hai và reviewer proxy vẫn là gate trước publish.
3. Hợp nhất `LEGAL_CONCEPT` đồng nghĩa bằng canonical existing ID, lưu redirect và
   gộp evidence; không dùng cạnh `SAME_AS` để che duplicate.
4. `SUPPORTED_BY` chỉ là cạnh provenance ảo suy từ `entity-tree-mapping.json`,
   không phải relation pháp lý và không được tính vào semantic connectivity.
5. Entity chưa có semantic relation vẫn được giữ làm `RETRIEVAL_ONLY` với lý do,
   không bị xóa khỏi catalog và không được dùng để mở rộng graph tùy ý.
6. Báo riêng full/semantic/grounding connectivity; không tối ưu giant component
   bằng `MAPPED_TO`, provenance hoặc co-occurrence edge.
7. Coverage repair dùng closed disposition, để LLM tạo candidate và review vòng
   hai; publisher chỉ cộng relation `APPROVED` vào Graph v2 và bắt buộc ownership
   `PROVISION → DOCUMENT` đúng một-một theo nguồn.

**Checkpoint GQ0 — đạt ngày 27/08/2026:** người thực hiện đã duyệt ontology/lớp
graph, task và quality gate. T30A đã khóa baseline hash-bound; ADR/spec được cập
nhật ở T30B trước khi gọi LLM từ T30C.

**Checkpoint GQ1 — đạt ngày 27/08/2026:** T30D đã review đủ 253 identity case,
reconcile hai nhóm redirect xung đột, không merge ba cụm khác phạm vi và reject ba
document mention bị gán nhầm `PROVISION`. Canonical set có 839 entity, 12 redirect
đã flatten và gộp evidence. Năm phrase còn mơ hồ đều được khai báo tường minh;
resolver chỉ nhận cả nhóm khi đủ ngân sách kết quả, không cắt lấy một entity theo
thứ tự ID.

**Checkpoint GQ2 — đạt:** Tree/mapping vẫn toàn vẹn; mọi isolate được phân loại;
relation mới đạt precision review; graph/resolver không có ambiguity âm thầm hoặc
regression top-5 trên development set.

**Graph v3 repair — hoàn tất ngày 27/08/2026:** 30/30 coverage context được xử lý,
8 relation mới qua review, quality audit `PASS`; full isolate giảm 22→17 nhưng 320
semantic isolate được giữ trung thực. Trực quan hóa Full/Semantic/Grounding không
dùng cạnh provenance để làm đẹp semantic metric. T30G và paired pilot T30I vẫn là
gate tiếp theo trước benchmark.

**Graph v4 closed coverage — đã duyệt ngày 28/08/2026:** thực hiện T30J–T30M trước
T30G/T30I. Entity extraction chạy hai pass, chia context theo nhóm target Tree node
nhỏ và bắt buộc đúng một disposition/target. Sau canonical review, sáu relation
được trích xuất/review lại và Graph/Mapping v4 được full rebuild; Graph v3 giữ làm
baseline. Isolate còn lại phải được phân loại có chọn lọc, với gate
`unclassifiedIsolateCount = 0`, không ép tổng isolate về 0.

**Graph v4 final — hoàn tất kỹ thuật ngày 30/08/2026:** Relation v4 đạt 405/405,
2.388/2.406 candidate được duyệt và precision sample đạt 100%. Selective isolate
audit phân loại đủ 399 case; 178 relation repair cùng 10 ownership edge đã qua
LLM/review được publish. Graph final có 1.667 entity/2.576 relation, mapping phủ
1.250/1.250 `PROVISION`, quality `PASS`; 7 full isolate còn lại đều có disposition
`JUSTIFIED_RETRIEVAL_ONLY` và giant component đạt 99,58%.

**Graph v4.1 selective cleanup — hoàn tất ngày 30/08/2026:** bảy full isolate được
tái phân xử theo ADR-0017. Hai relation được DeepSeek-V4-Flash đề xuất; review vòng hai
duyệt một `REGULATES` và bác một `DEFINED_IN`. Publisher giữ 3 retrieval-only, gộp 1,
retire 2 và thêm 1 relation, tạo Graph 1.664 entity/2.577 relation cùng mapping/redirect
đồng bộ. Quality `PASS`, còn 3 full isolate/209 semantic isolate và giant component
99,82%. Paired pilot hai lần giữ cùng signature, Recall@5 `1,0000`, không regression
so với v4.

**Checkpoint R2-v2 — sẵn sàng phê duyệt ngày 30/08/2026:** paired pilot Graph v4.1
final đạt Hierarchical Recall@5 `1,0000`, không regression top-5 và có cùng result
signature qua hai lần chạy. Artifact/config/hash đã được khóa kỹ thuật trong
`r2-lock-v2.json` ở trạng thái `READY_FOR_USER_APPROVAL`. Chưa bắt đầu T15–T18
cho tới khi người thực hiện phê duyệt checkpoint.

### Giai đoạn 3B — Biên soạn và khóa benchmark (`T15–T18`)

- Giữ nguyên sampling/rubric đã định ở T13, biên soạn/review khoảng 150 trường hợp.
- Không dùng benchmark để thay đổi content representation, retrieval, graph,
  traversal hoặc prompt/config đã khóa tại R2.

**Checkpoint B1:** manifest/hash benchmark khóa, route/evidence/citation rubric đủ,
không overlap development/SFT và chưa chạy final evaluation.

### Giai đoạn 4 — Adaptive workflow (`T31–T38`)

- Provider adapter/fake provider.
- Clarification, Routing, General LLM, grounded generator/verifier.
- Bounded state graph và integration test các hành vi.

**Checkpoint A1:** Standard, Hierarchical, General, Clarification và Abstention đi
đúng edge; General không citation; repair không quá một lần.

### Giai đoạn 5 — QLoRA Qwen (`T39–T44`)

- Chuẩn bị/validation SFT dataset có license và leakage check.
- Pilot 2B để chốt compute/config.
- Train 2B, 4B và 9B, lưu adapter checksum/run manifest ngoài Git.

**Checkpoint M1:** đủ ba adapter/run manifest, config so sánh được và fixed-context
generation sẵn sàng.

### Giai đoạn 6 — API và web (`T45–T49`)

- Health/answers/source/SSE API.
- Typed web client, chat/citation/source/trace/error states.
- Browser E2E và live-provider smoke opt-in.

**Checkpoint P1:** luồng bảo vệ chạy trên Chromium bằng fake provider, sau đó smoke
test live provider có kiểm soát.

### Giai đoạn 7 — Đánh giá và hoàn thiện (`T50–T55`)

- Metric harness và fixed evidence contexts.
- Thí nghiệm A Standard vs Hierarchical.
- Thí nghiệm B `(2B,4B,9B)×(Base,SFT)`.
- Thí nghiệm C workflow end-to-end.
- Phân tích lỗi, tài liệu tái lập và diễn tập bảo vệ.

**Checkpoint E1:** mọi số liệu truy vết tới artifact hash; báo cáo kết quả âm trung
thực; demo có phương án provider/offline dự phòng.

## Phân bổ 16 tuần

| Tuần | Công việc | Ngày dự kiến |
|---|---|---:|
| 1 | Phạm vi, repo, baseline hiện trạng | 2 |
| 2–4 | Corpus sạch, Qwen audit và hierarchy tree | 6 |
| 5 | Retrieval contract + evaluation schema/development set nhỏ | 1 |
| 6–8 | Standard RAG | 3 |
| 5–9 | SFT preparation/pilot chạy xen kẽ | 3 |
| 9–11 | Entity graph + Hierarchical RAG | 6 |
| 12 | Biên soạn/review/khóa benchmark đầy đủ | 2 |
| 12–13 | Adaptive workflow | 4 |
| 14–15 | API/web và QLoRA runs xen kẽ | 3 |
| 15 | Ba thí nghiệm và report | 1 |
| 16 | Tái lập, tài liệu, diễn tập | 1 |
| **Tổng phiên chủ động** |  | **32** |

Training job có thể chạy ngoài giờ nhưng thời gian setup, theo dõi và đánh giá vẫn
tính vào kế hoạch. Nếu chậm, giảm số trial/hyperparameter và độ đẹp UI trước;
không bỏ ba model cuối, provenance, benchmark, verifier hoặc thí nghiệm chính.

## Công việc tuần tự và xen kẽ

### Bắt buộc tuần tự

- Clean schema → clean dataset → tree/index.
- Tree/graph contracts → mapping → traversal/expansion.
- Retriever contracts → workflow → API → frontend.
- Evaluation schema → development set nhỏ → Standard/Hierarchical pilot.
- Khóa retrieval/graph config tại R2 → biên soạn/review → khóa benchmark → final evaluation.
- SFT data → 2B pilot → final 2B/4B/9B runs.

### Có thể xen kẽ

- Chuẩn bị sampling/rubric ở T13–T14; biên soạn benchmark đầy đủ sau R2.
- SFT preparation/training sau leakage contract, song song runtime development.
- Frontend static states sau khi public response union được khóa.
- Thesis notes/figures sau khi report schema ổn định.

## Verification strategy

- Unit/golden tests cho data, tree, graph, routing, citation và metrics.
- Contract tests cho hai retriever và mọi provider adapter.
- Fake LLM cho workflow/API/browser test xác định.
- Qdrant collection tạm và graph JSON fixture cho integration tests.
- Live provider là opt-in, không thay unit/integration tests.
- Mọi run lưu dataset/index/benchmark/prompt/model/config hash và seed.

## Definition of Done

- Acceptance criteria và verification của task đạt.
- Focused tests, lint/type/build liên quan đều xanh.
- Không sửa nguồn, mất provenance, lộ secret hoặc commit checkpoint/cache.
- Không thêm refactor/tính năng ngoài task.
- Contract/tài liệu công khai được cập nhật cùng thay đổi.
- Checkpoint lớn được người thực hiện duyệt trước giai đoạn phụ thuộc.

## Cut line quản lý rủi ro

### Bắt buộc

- Ba-document clean corpus/tree/provenance.
- Standard RAG và Hierarchical Tree–Graph RAG.
- Clarification/Router/General/Grounded verifier có giới hạn.
- Benchmark và ba thí nghiệm A/B/C.
- QLoRA final 2B/4B/9B với run manifest.
- API/web tối thiểu hoặc giao diện demo tương đương.

### Có thể đơn giản hóa

- Toàn bộ candidate entity/relation ở T25–T26 do LLM sinh từ clean Tree có giới
  hạn; alias normalization/deduplication chỉ xử lý candidate, không tự tạo graph.
- LLM không tự sửa Tree hoặc phê duyệt graph; schema, evidence và human review
  quyết định candidate nào được dùng cho retrieval.
- Graph một hop mặc định; không Neo4j.
- Rule-based router fallback nếu LLM router không ổn định.
- Dataset SFT nhỏ hơn và ít hyperparameter trial hơn sau pilot.
- Bỏ UI polish, streaming nâng cao hoặc PDF preview đẹp.

### Sau MVP

- Corpus thứ tư, ontology rộng, Neo4j, authentication, persistence và deployment
  production.

## Rủi ro chính

| Rủi ro | Giảm thiểu |
|---|---|
| OCR/page map hoặc phân đoạn Tree sai | Golden fixture, deterministic validator, Qwen audit có evidence, human review và chặn publish khi failed/unresolved. |
| Graph relation sai | Allowlist, supporting node, confidence/review, hop limit. |
| Hierarchical không hơn Standard | Pilot fail-fast, phân tích theo nhóm, báo âm trung thực. |
| Router/agent không ổn định | Typed schema, fake provider, fallback, bounded graph. |
| General gây hiểu nhầm | Notice bắt buộc, citations rỗng, benchmark riêng. |
| QLoRA vượt compute | Pilot 2B, cap dataset, ít trial, log compute. |
| SFT/benchmark leakage | Tách manifest/hash và validator overlap. |
| Benchmark biên soạn sau implementation gây confirmation bias | Định trước sampling/rubric, khóa config tại R2, review nguồn 100% và cấm tune bằng test. |
| Provider lỗi lúc bảo vệ | Timeout, fake/offline scenario và kịch bản dự phòng. |
| Scope phình | ADR-0001/0002/0003, allowlist và cut line. |

## Quy tắc thay đổi phạm vi

Mọi đề xuất mới phải nêu requirement/RQ phục vụ, task bị thay thế, ảnh hưởng tới
biến thí nghiệm và checkpoint. Nếu chưa rõ, đưa vào “Sau MVP”, không triển khai.
