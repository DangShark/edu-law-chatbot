# Specification: Adaptive Legal Tree–Graph RAG

## Cập nhật 02/10/2026 — ADR-0045 / T79

Toàn bộ query-time LLM (clarification/router/BookRAG planner/generator/semantic
verifier/bounded repair) dùng Qwen3.5-4B remote trên Colab Pro/L4. DeepSeek chính
thức giữ cho xây dữ liệu và LLM-as-a-judge offline; QLoRA vẫn là thí nghiệm riêng.
Không fallback thương mại, không đổi Hybrid/BookRAG/local AITeamVN/citation gates.
Greedy temperature=0, non-thinking mặc định; deep thinking opt-in để ablation.
Client/host/wiring đã test offline, **chưa activation L4/transport/quality pilot**.
[Contract](colab-remote-llm-inference-v1.md) và
[ADR-0045](../decisions/0045-colab-remote-inference-query-time.md) supersede phần
query-time DeepSeek/FPT/high ở mô tả lịch sử dưới đây, không supersede dữ liệu/judge.

## Cập nhật 02/10/2026 — ADR-0044 / T78I

Router phân biệt tra cứu độc lập với phụ thuộc giữa căn cứ (multi-hop), không
theo số văn bản/tình huống cá nhân hoặc phép tính đơn giản. Requested documents
trong question được bảo toàn qua cohort/context và các lượt phân tích lại.
Năm cohort/nhập học không được thêm vào danh sách năm quy chế. Fallback online
là Hierarchy-only, không BOTH. Xem [ADR-0044](../decisions/0044-router-phu-thuoc-can-cu-va-requested-scope.md).

## Cập nhật 02/10/2026 — ADR-0043 / T78

LLM router chọn Hybrid dense + BM25 + RRF hoặc Hierarchy/BookRAG. BookRAG là
implementation nhánh Hierarchy, không thay cả Adaptive. Scope nhiều văn bản
không tự ép Hierarchy; tra cứu/so sánh trực tiếp có thể dùng Hybrid. Output Hybrid
hợp lệ được giữ; low-confidence/invalid fallback Hierarchy. Hybrid thiếu evidence/
document coverage được nâng một lần có trace; không dùng BOTH thường trực.
Giữ generator/verifier/repair có giới hạn và model AITeamVN đã pin.
[ADR-0043](../decisions/0043-khoi-phuc-adaptive-hybrid-bookrag.md) thay policy
single-retriever bên dưới; status/todo ghi tình trạng triển khai thực tế.

## Cập nhật đã chốt 01/10/2026 — ADR-0042

Theo [ADR-0042](../decisions/0042-bookrag-retrieval-va-aiteamvn-2048.md), grounded
runtime dùng một BookRAG-style retriever với AITeamVN 2.048; Hybrid/v4.2/BOTH
được chuyển sang evaluation offline. Clarification, document/cohort scope,
GENERAL_LLM, Citation Verifier và QLoRA không đổi trách nhiệm. Các đoạn mô tả
hai retriever online ở dưới là thiết kế lịch sử, không còn policy runtime.

Profile import BookRAG giữ ontology DOCUMENT/PROVISION/LEGAL_CONCEPT/
APPLICABILITY_SCOPE cùng REGULATES/DEFINED_IN/REFERS_TO/APPLIES_TO/SUPERSEDES/
EXCEPTION_TO. Quy tắc loại EXCEPTION_TO và COHORT_PERIOD của schema cũ chỉ áp
dụng pipeline/baseline lịch sử; không áp vào index BookRAG nhập nguyên bản.
MAPPED_TO là ownership, không phải semantic edge dùng trong PPR. Không tạo
tài liệu thứ tư hoặc đổi citation của 3626/2022 khỏi bản scan canonical.

Context tối đa 36.000 byte UTF-8 sau family selection; 2.048 là giới hạn token
embedding từng text. Không cắt tiếp còn 4/12 evidence mỗi document hoặc gọi
retrieval lại khi repair answer. Review status source giữ nguyên; authorization
activate bundle ghi riêng. Code/artifact/verification hiện hành nằm trong
[plan tích hợp](../../tasks/edu-law-bookrag-integration-plan.md).

## Kiểm soát tài liệu

| Trường | Giá trị |
|---|---|
| Tên đề tài | Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng |
| Trạng thái | Phạm vi đã xác nhận; chi tiết kỹ thuật chờ duyệt trước khi triển khai từng giai đoạn |
| Phiên bản | 0.22.0 |
| Ngày cập nhật | 2026-10-02 |
| Chủ sở hữu | Người thực hiện khóa luận |
| Ý định nguồn | `docs/intent/edu-law-chatbot.md` |
| ADR phạm vi corpus | `docs/decisions/0001-khoa-pham-vi-corpus-quy-che-dao-tao-dai-hoc.md` |
| ADR kiến trúc | `docs/decisions/0002-giu-kien-truc-adaptive-tree-graph-rag.md` |
| ADR giới hạn model/deadline | `docs/decisions/0020-gioi-han-qlora-va-deadline-khoa-luan.md` |
| ADR LLM query-time / offline | `docs/decisions/0045-colab-remote-inference-query-time.md` / ADR-0035 cho DeepSeek offline |
| ADR embedding hiện hành | `docs/decisions/0041-chuyen-sang-aiteamvn-vietnamese-embedding.md` |
| ADR prompt và trình bày căn cứ | `docs/decisions/0033-prompt-va-can-cu-doc-duoc-cho-sinh-vien.md` |
| ADR phạm vi đánh giá | `docs/decisions/0021-gioi-han-danh-gia-tang-2-va-3.md` |
| ADR ontology MVP | `docs/decisions/0003-gioi-han-ontology-legal-tree-graph-mvp.md` |
| ADR LLM audit dữ liệu sạch | `docs/decisions/0004-dung-llm-phat-hien-ca-dang-ngo-truoc-khi-publish.md` |
| ADR thứ tự retrieval/benchmark | `docs/decisions/0005-uu-tien-retrieval-graph-truoc-benchmark-day-du.md` |
| ADR model rotation khi audit | `docs/decisions/0006-cho-phep-luan-chuyen-model-khi-resume-qwen-audit.md` |
| ADR LLM extraction graph | `docs/decisions/0007-dung-llm-tao-toan-bo-candidate-entity-relation.md` |
| ADR Standard RAG | `docs/decisions/0008-khoa-standard-rag-hybrid-tren-article-chunk.md` |
| ADR provider graph extraction | `docs/decisions/0009-dung-deepseek-v4-flash-qua-fpt-cho-graph-extraction.md` |
| ADR ngữ nghĩa relation/ngân sách T26 | `docs/decisions/0010-khoa-ngu-nghia-relation-va-ngan-sach-context-t26.md` |
| ADR review/publish graph | `docs/decisions/0011-khoa-review-gate-va-publish-clean-graph-t27.md` |
| ADR Hierarchical RAG/R2 | `docs/decisions/0012-khoa-hierarchical-rag-va-checkpoint-r2.md` |
| ADR ontology/quality Graph v2 | `docs/decisions/0013-cai-thien-ontology-va-chat-luong-tree-graph-v2.md` |
| ADR coverage repair/Graph v3 | `docs/decisions/0014-sua-coverage-va-xuat-ban-graph-v3.md` |
| ADR closed coverage/Graph v4 | `docs/decisions/0015-closed-coverage-entity-extraction-va-graph-v4.md` |
| ADR publication Graph v4/retrieval so sánh | `docs/decisions/0016-khoa-publication-graph-v4-va-retrieval-so-sanh.md` |
| ADR selective isolate cleanup/Graph v4.1 | `docs/decisions/0017-xu-ly-chon-loc-full-isolate-va-publish-graph-v4-1.md` |
| ADR tổ chức `rag_engine` | `docs/decisions/0018-to-chuc-rag-engine-theo-capability-va-loai-code-phien-ban-cu.md` |

Tài liệu này là nguồn sự thật về yêu cầu sản phẩm và thiết kế thực nghiệm. Khi
implementation, kế hoạch hoặc README mâu thuẫn với tài liệu này, phải cập nhật
hoặc nêu rõ mâu thuẫn trước khi tiếp tục.

## 1. Mục tiêu

Bổ sung sửa lỗi theo ADR-0019: node có thể lưu `sourceFragments` theo thứ tự dòng
nguồn để tái dựng evidence mà không đảo đoạn kết của Khoản/Điều. ContentUnit/Evidence
có `coveredNodeIds` cho các node thực sự được đưa vào aggregate. SourceResolver của
Điều phải cùng phạm vi text/trang với retrieval; citation Khoản/Điểm vẫn resolve
node chính xác, không được suy ra claim entailment chỉ từ coverage.

Metric evidence dùng exact ID hoặc explicit aggregate coverage, không dùng prefix
để coi một node con là đủ cho toàn node cha. Acceptable evidence tính relevance/MRR,
không tự thay mọi required evidence. Pilot phải khóa đúng artifact dùng lúc chạy.
Tree v1.1/Graph–Mapping v4.2 là bộ sửa lỗi riêng; mọi bản cũ giữ nguyên byte/hash
trong archive ngoài `data/processed/` theo ADR-0028. Manifest
review ghi `ASSISTANT_SOURCE_REVIEW`, không phải full human semantic audit.
Báo cáo thí nghiệm lịch sử được lưu nguyên byte ngoài `data/reports/` theo
ADR-0029; các biên bản khóa R2 vẫn đối chiếu SHA-256 bản gốc.

Xây dựng một hệ thống giúp sinh viên hỏi bằng tiếng Việt về ba quy chế đào tạo
đại học của ĐHQGHN. Hệ thống phải truy xuất đúng tài liệu và đúng đoạn bằng chứng,
sau đó tạo câu trả lời dựa trên chính bằng chứng đó và cung cấp citation để người
dùng tự kiểm chứng.

Phương pháp đã thống nhất là **Adaptive Legal Tree–Graph RAG**. Workflow có giới
hạn hỏi làm rõ khi cần, định tuyến giữa Standard RAG, Hierarchical RAG và General
LLM, sau đó kiểm tra câu trả lời/citation của hai nhánh RAG. Hierarchical RAG dùng
cây cấu trúc văn bản kết hợp entity graph giới hạn và mapping về node bằng chứng.

Nhánh nghiên cứu offline fine-tune Qwen 3.5 Base 2B và 4B bằng QLoRA, rồi so
sánh Base/SFT trên fixed evidence context. Fine-tuning không dùng để ghi nhớ ba
quy chế và không là dependency của demo.

### 1.1 Định nghĩa “truy vấn”

Một truy vấn hoàn chỉnh gồm:

1. Tiếp nhận và chuẩn hóa câu hỏi.
2. Xác định câu hỏi có nằm trong phạm vi corpus hay không.
3. Truy xuất đúng document và content node cần thiết.
4. Sinh câu trả lời chỉ từ evidence đã chọn.
5. Gắn citation canonical và kiểm tra tính bám nguồn.
6. Từ chối kết luận nếu evidence không đủ.

Retrieval và question answering là hai phần bắt buộc của cùng một hệ thống.

### 1.2 Người dùng mục tiêu

Sinh viên cần hiểu quy chế đào tạo đại học ĐHQGHN và muốn kiểm tra câu trả lời tới
đúng văn bản, điều, khoản, điểm hoặc trang nguồn.

### 1.3 Câu hỏi nghiên cứu

**RQ chính:** Việc kết hợp cấu trúc phân cấp văn bản, đồ thị quan hệ pháp lý và
cơ chế định tuyến thích ứng có cải thiện độ chính xác câu trả lời, độ đầy đủ bằng
chứng và độ chính xác trích dẫn so với Standard RAG hay không?

**RQ phụ:**

1. Nhóm câu hỏi nào hưởng lợi rõ nhất từ Hierarchical RAG?
2. Router chọn đúng `HYBRID_RAG`, `HIERARCHICAL_RAG` và `GENERAL_LLM` đến mức nào?
3. Citation verifier có giảm câu trả lời không bám nguồn hay không?
4. Khi cố định evidence context, kích thước Qwen 2B/4B và QLoRA ảnh hưởng thế
   nào tới correctness, faithfulness và citation use?

### 1.4 Không phải mục tiêu

- Tư vấn pháp lý hoặc quyết định thay cơ quan có thẩm quyền.
- Mở rộng corpus sang sau đại học, nhân sự, đầu tư hoặc hành chính.
- Knowledge graph pháp luật đầy đủ hoặc tái triển khai nguyên bản BookRAG.
- Agent tự do, tranh luận, tự ủy quyền hoặc vòng lặp không giới hạn.
- Dùng model SFT để ghi nhớ corpus hoặc làm dependency của demo.
- Huấn luyện foundation model từ đầu, authentication hoặc giao diện production cầu kỳ.

## 2. Thuật ngữ

| Thuật ngữ | Nghĩa trong dự án |
|---|---|
| Corpus | Đúng ba logical document 3079/2010, 5115/2014 và 3626/2022. |
| Canonical document | PDF được dùng làm nguồn index, provenance và citation cuối cùng. |
| Extraction support | Bản text 3626/2022 chỉ hỗ trợ trích xuất, không phải document thứ tư. |
| Content node | Đơn vị nội dung có cấu trúc như document, document part, chapter, article, clause hoặc point. |
| Evidence | Content node được retrieval chọn và được phép cung cấp cho answer generator. |
| Standard RAG | Dense + lexical retrieval, hợp nhất bằng RRF, có thể rerank, không mở rộng tree/graph. |
| Hierarchical RAG | Entity retrieval/traversal, mapping về tree node, mở rộng context cấu trúc rồi rerank. |
| General LLM | Trả lời câu rõ ràng ngoài miền, không retrieval/citation ĐHQGHN. |
| Legal Tree–Graph Index | Cây phân cấp, entity graph, mapping và vector/sparse index từ dữ liệu sạch. |
| Adaptive workflow | Clarification và Routing chọn nhánh xử lý có giới hạn. |
| Grounded answer | Câu trả lời có các kết luận thực chất được evidence hỗ trợ. |
| Citation | Tham chiếu từ câu trả lời tới metadata canonical của evidence. |
| Development set | Câu hỏi dùng để xây dựng và tinh chỉnh; không dùng để báo kết quả cuối. |
| Benchmark | Tập test-only khoảng 150 trường hợp được kiểm duyệt và khóa bằng hash. |
| Fixed evidence context | Cùng tập evidence cho mọi điều kiện Base/SFT trong thí nghiệm model. |

## 3. Capability map

| Module ID | Trách nhiệm | Phụ thuộc |
|---|---|---|
| `corpus-pipeline` | Tạo dữ liệu sạch, node cấu trúc và provenance từ ba quy chế. | — |
| `tree-index` | Tạo/validation cây Document→DocumentPart→Chapter→Section→Article→Clause→Point. | `corpus-pipeline` |
| `standard-rag` | Dense + lexical retrieval, RRF/rerank làm đối chứng. | `tree-index` |
| `graph-index` | Entity graph giới hạn và mapping thực thể/quan hệ về tree node. | `tree-index` |
| `hierarchical-rag` | Graph traversal, tree expansion và final evidence rerank. | `standard-rag`, `graph-index` |
| `adaptive-workflow` | Clarification, Routing và control flow ba nhánh. | `standard-rag`, `hierarchical-rag` |
| `grounded-answering` | Chọn answer context thích nghi; sinh/kiểm tra answer, citation, tối đa hai repair và abstention. | `adaptive-workflow` |
| `general-llm` | Câu ngoài miền, không retrieval/citation và có nhãn rõ. | `adaptive-workflow` |
| `evaluation-foundation` | Development/benchmark schema, leakage rule và metric contracts. | `corpus-pipeline` |
| `sft-experiment` | Chuẩn bị dữ liệu và QLoRA Qwen 2B/4B offline. | `evaluation-foundation` |
| `final-evaluation` | Chạy A/B/C bằng metric Tầng 2/3 và phân tích lỗi; không có metric tổng Tầng 4. | `standard-rag`, `hierarchical-rag`, `adaptive-workflow`, `grounded-answering`, `sft-experiment`, `evaluation-foundation` |
| `demo` | API và web chat tối giản. | `grounded-answering`, `general-llm` |

Thứ tự đường găng:

```text
corpus-pipeline → tree-index → retrieval contracts
              → evaluation schema/development set → standard-rag
              → graph-index → hierarchical-rag → benchmark authoring/lock
standard-rag + hierarchical-rag → adaptive-workflow
adaptive-workflow → grounded-answering + general-llm → demo
external legal SFT data → sft-experiment → model evaluation
runtime modules + locked benchmark + sft-experiment → final-evaluation
```

Không thêm module mới vào đường găng nếu chưa cập nhật Specification và kế hoạch.

## 4. Phạm vi dữ liệu

### 4.1 Ba logical document canonical

| Document ID | Văn bản | Nguồn canonical |
|---|---|---|
| `vnu_qd_3079_2010` | Quyết định 3079/QĐ-ĐHQGHN năm 2010 | `data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf` |
| `vnu_qd_5115_2014` | Quyết định 5115/QĐ-ĐHQGHN năm 2014 | `data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf` |
| `vnu_qd_3626_2022` | Quyết định 3626/QĐ-ĐHQGHN năm 2022 | `data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf` |

`data/main_data/extraction_support/3626_2022_quy_che_dao_tao_dai_hoc_ban_text.pdf`
chỉ hỗ trợ lấy text. Mọi page/node/citation của 3626/2022 phải ánh xạ về bản scan
canonical.

### 4.2 Quy tắc dữ liệu

- `data/raw/` và `data/main_data/` là bất biến.
- Pipeline chỉ đọc file trong allowlist cấu hình.
- Mỗi artifact phải truy vết được về document ID, canonical path, SHA-256 và trang.
- Trang `PENDING_VLM` hoặc `FAILED` không được xuất bản như dữ liệu hoàn tất.
- Không sửa, diễn giải lại hoặc tự bổ sung nội dung pháp lý khi chuẩn hóa.
- Không index bản extraction support như một document riêng.

## 5. Trải nghiệm end-to-end

### 5.1 Câu hỏi trực tiếp

Ví dụ: “Theo quy chế 2022, điều kiện được đăng ký học cải thiện là gì?”

1. Clarification xác nhận không cần hỏi thêm.
2. Router chọn `HYBRID_RAG`.
3. Retrieval lấy các node gần nhất, ưu tiên một hoặc vài điều khoản.
4. Generator trả lời từ evidence và gắn citation.

### 5.2 Câu hỏi cần ngữ cảnh cấu trúc

Ví dụ: câu hỏi về một quy trình gồm nhiều bước hoặc ngoại lệ ở khoản liền kề.

1. Router chọn `HIERARCHICAL_RAG`.
2. Entity retrieval tìm thực thể/khái niệm và graph relation liên quan.
3. Traversal theo allowlist ánh xạ kết quả về tree node.
4. Tree expansion thêm parent/child/sibling/referenced node có giới hạn.
5. Candidate graph/tree được hợp nhất với dense/lexical rồi rerank.

### 5.3 Câu hỏi so sánh nhiều văn bản hoặc giai đoạn

1. Router chọn `HYBRID_RAG` khi đối chiếu các quy định trực tiếp độc lập;
   chọn `HIERARCHICAL_RAG` khi cần nối căn cứ/chuyển tiếp/phạm vi áp dụng để
   kết luận. Reason `TEMPORAL_COMPARISON` không tự ép nhánh.
2. Retrieval lấy riêng evidence của các văn bản/giai đoạn cần so sánh.
3. Ở nhánh Hierarchy, graph/tree relation hỗ trợ nối căn cứ khi có bằng chứng.
4. Câu trả lời nhóm citation theo giai đoạn và không trộn quy định.

### 5.4 Câu hỏi ngoài phạm vi

Router chọn `GENERAL_LLM`. Câu hỏi bỏ qua retrieval và citation verifier, response
có `answerMode=GENERAL_KNOWLEDGE`, `citations=[]` và lời từ chối cố định rằng
chatbot chỉ hỗ trợ ba quy chế. Tên route/mode được giữ để tương thích API v1;
nhánh này không gọi provider LLM.

### 5.5 Evidence không đủ

Hệ thống trả `INSUFFICIENT_EVIDENCE`, nêu rõ không đủ căn cứ trong corpus và không
fallback sang `GENERAL_LLM` hoặc dùng kiến thức tham số để lấp phần thiếu.

### 5.6 Thiếu thông tin có thể làm đổi kết luận

Với câu tra cứu quy chế không nêu thời gian hoặc văn bản, hệ thống truy xuất cả ba
quy chế và trình bày câu trả lời có điều kiện. Hệ thống chỉ hỏi lại khóa/năm/giai
đoạn khi thiếu sự kiện cá nhân khiến ngay cả câu trả lời có điều kiện cũng không
thể kết luận. Năm học lịch sử không được tự đổi thành năm tuyển sinh.

### 5.7 Hợp đồng prompt và trình bày đáp án

Theo ADR-0033 và ADR-0034, prompt tiếng Việt tách dữ kiện tình huống khỏi quy định trong
evidence. Generator được suy luận từ nhiều điều khoản khi đủ tiền đề, phải trả
đủ các vế hỏi và giữ rõ điều kiện/ngoại lệ; không biến quyền đề nghị thành tự động
được chấp thuận. Verifier kiểm các nguồn thật sự được dẫn, độ đầy đủ và tính áp
dụng, không đòi nguồn viết sẵn kết luận cho đúng tình huống hoặc đánh trượt văn phong.
Repair nhận cả bản nháp cũ cùng feedback, vẫn tối đa một lượt.
Với 2–4 vế tường minh, generator trả đúng một section `Q1..Qn` cho mỗi vế;
section thiếu căn cứ hợp lệ không xóa section khác đã được xác minh. Thân đáp án
chỉ hiện `[E#]`; tên quy chế có năm và Điều/Khoản/Điểm/trang nằm ở metadata/thẻ nguồn.

Sau PASS, renderer giữ nội dung/thứ tự claim và phép tính, thêm dòng căn cứ đọc
được từ metadata trước nhãn `[E#]`; không tự tạo số Điều/Khoản hoặc đổi nghĩa.
Phép tính có nhãn phải thành claim riêng để kiểm số học, không lẫn trong văn xuôi.
Prompt không thay thế retrieval đủ nguồn, validation hay đánh giá độc lập của người.

## 6. Kiến trúc mục tiêu

```text
Next.js Web → FastAPI Query API → Compiled bounded workflow
                                      │
                                      ├── Clarification Agent
                                      ├── Routing Agent
                                      ├── General LLM Agent ─────────→ General Answer
                                      ├── Standard Retrieval Agent ───┐
                                      ├── Hierarchical Retrieval Agent │
                                      │      ├── Entity Graph JSON      ├── Qdrant
                                      │      ├── Entity↔Tree Mapping    │   dense+sparse
                                      │      └── Hierarchy Tree         │
                                      └── Answer & Citation Verifier ──┘

Offline:
3 PDFs → clean data → tree/graph/indexes
Locked benchmark → A/B/C evaluation (semantic/retrieval/answer/verifier only)
External legal SFT data → QLoRA Qwen 2B/4B → fixed-context evaluation
```

Các retriever phải dùng chung interface và output `Evidence`. Node workflow không
gọi trực tiếp lẫn nhau ngoài edge đã định nghĩa. Grounded answer chỉ được repair
tối đa một lần; verification lỗi lần hai phải abstain. General LLM không đi qua
retrieval/citation verification.

## 7. Yêu cầu chức năng

### 7.1 `corpus-pipeline`

| ID | Yêu cầu |
|---|---|
| DATA-001 | Manifest phải có đúng ba canonical document và một extraction-support representation. |
| DATA-002 | Mỗi file phải lưu path, role, byte size, page count, SHA-256 và raw provenance khi có. |
| DATA-003 | Mỗi trang phải có trạng thái extraction và canonical page mapping. |
| DATA-004 | Normalization phải có tính xác định, idempotent và bảo toàn nghĩa. |
| DATA-005 | Phân đoạn phải nhận diện document/document-part/chapter/section/article/clause/point khi nguồn có; mục lục và header/footer không tạo node nội dung trùng. |
| DATA-006 | Mỗi node phải giữ source text, normalized text, hierarchy path và canonical page range. |
| DATA-007 | Node ID phải ổn định với cùng document identity và structural path. |
| DATA-008 | Validator phải từ chối orphan, duplicate ID, sai thứ tự và thiếu provenance. |
| DATA-009 | Quality report phải liệt kê trang pending/failed và node cần review. |
| DATA-010 | Sau deterministic validation, Qwen text LLM được phép phát hiện ca đáng ngờ nhưng không được sửa text, hierarchy hoặc provenance; mỗi finding phải có category, severity, confidence, evidence quote/node, model, prompt version và trạng thái `UNREVIEWED`. Audit được phép luân chuyển model khi resume nếu candidate/manifest/prompt không đổi; batch lưu danh sách model và từng node/failure lưu đúng model thực tế. |
| DATA-011 | Output LLM sai schema hoặc không có evidence nguyên văn bị từ chối; không finding/confidence cao không tự động phê duyệt node. |
| DATA-012 | Chỉ dataset hoàn tất deterministic gate và human-review gate mới được chuyển sang lập index. |
| DATA-013 | LLM hoặc luật offline được phép tạo `review-suggestions` để rút gọn công việc rà soát, nhưng artifact phải ghi rõ không có thẩm quyền, khóa bằng hash candidate/audit/human-review, giữ provenance model/phương pháp theo từng node, từ chối evidence không nguyên văn và không được tự ghi quyết định vào `human-review.json`. |
| DATA-014 | Đoạn không có số hiệu chỉ được chuyển khỏi node sâu nhất bằng annotation `TREE_SCOPE: ARTICLE/CLAUSE` đã đối chiếu. Mỗi annotation phải khớp SHA-256 của `canonical page + scope + dòng nội dung kế tiếp` trong allowlist `reviewed_tree_scope_annotations_sha256` ở front matter; annotation chưa được duyệt phải làm parser dừng. Annotation không được xuất hiện trong `sourceText` và không được sửa câu chữ nguồn. |
| DATA-015 | Kết quả audit chỉ được tái dùng khi context không đổi; context thay đổi sau hiệu đính phải mang failure `CONTEXT_INVALIDATED_AFTER_CORRECTION` và qua review gate. Quality report phải tách failure này khỏi `INVALID_MODEL_OUTPUT`. |

### 7.2 Hợp đồng content node

```json
{
  "schemaVersion": "1.0",
  "nodeId": "node:vnu_qd_3626_2022:attached_regulation:article_10:clause_2",
  "documentId": "vnu_qd_3626_2022",
  "nodeType": "CLAUSE",
  "documentPartType": null,
  "label": "Khoản 2",
  "parentNodeId": "node:vnu_qd_3626_2022:attached_regulation:article_10",
  "order": 2,
  "hierarchyPath": ["Quyết định 3626", "Quy chế đính kèm", "Điều 10", "Khoản 2"],
  "sourceText": "Nội dung trích xuất",
  "normalizedText": "Nội dung chuẩn hóa",
  "provenance": {
    "canonicalPath": "data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf",
    "canonicalSha256": "<sha256-pdf-canonical>",
    "canonicalPageStart": 12,
    "canonicalPageEnd": 12,
    "sourceTextSha256": "<sha256-source-text>",
    "extractionMethod": "SUPPORT_TEXT",
    "supportPath": "data/main_data/extraction_support/3626_2022_quy_che_dao_tao_dai_hoc_ban_text.pdf",
    "supportSha256": "<sha256-pdf-support>",
    "supportPageStart": 11,
    "supportPageEnd": 11
  },
  "reviewStatus": "REVIEWED"
}
```

Public JSON dùng camelCase; code Python dùng snake_case. Với `SUPPORT_TEXT`, bốn
trường support là bắt buộc và page range phải ánh xạ về canonical scan. Schema
boundary được triển khai bằng Pydantic trong `edu_law_data.schemas`.

### 7.3 Legal Tree–Graph Index

Graph/Mapping v5 độc lập theo yêu cầu 08/09/2026 dùng Gradient-based ER tham khảo
BookRAG (ADR-0023, T61A–T61E). Các lần Gradient ER mới dùng embedding
`AITeamVN/Vietnamese_Embedding` tại revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568` (1.024 chiều, normalized,
không prefix, max 2.048 token theo ADR-0041), reranker
`AITeamVN/Vietnamese_Reranker`, LLM `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua
API chính thức của DeepSeek cho dựng graph.
Gradient bám code tác giả: `current >= previous * g`, `g = 0.6`, previous cập
nhật mỗi candidate được chọn; sửa kiểm tra chọn hết thành so sánh hai độ dài
để tạo NEW, có ghi nhận bug fix. Không dùng phép chia trong pseudocode paper.
Input contract, revision/dimension/score semantics và thông số vận hành còn
phải kiểm chứng trước full run; không tự thay model hoặc coi raw logit là
xác suất. Các yêu cầu dưới đây tiếp tục áp dụng; không đổi artifact
Graph v5 đã publish, review gate hoặc cho phép tự động publish v5. Artifact
hiện hành giữ provenance model tại thời điểm sinh. Chi tiết input/policy được
khóa trong `docs/specs/gradient-er-v5-contract.md` (T61A); code tác giả gọi LLM
selection cả với singleton sau gradient. T61A đã có validator/audit;
T61B1 đã có score/gradient selection offline, chưa có full ER/runtime v5.

| ID | Yêu cầu |
|---|---|
| INDEX-001 | Cây chỉ được tạo từ clean node hợp lệ và phải từ chối cycle, orphan, duplicate ID, sai thứ tự. |
| INDEX-002 | Entity graph MVP chỉ kích hoạt `DOCUMENT`, `PROVISION`, `LEGAL_CONCEPT`, `COHORT_PERIOD`; `ORGANIZATION` để sau MVP. |
| INDEX-003 | Graph v2 gồm sáu relation vật lý `MAPPED_TO`, `DEFINED_IN`, `REFERS_TO`, `APPLIES_TO`, `SUPERSEDES`, `REGULATES`; `AMENDS`, `EXCEPTION_TO`, mention, co-occurrence và similarity edge nằm ngoài phạm vi. |
| INDEX-004 | Mỗi relation dùng retrieval phải có supporting tree node ID hoặc trạng thái unresolved/rejected. |
| INDEX-005 | Traversal mặc định bỏ qua relation unresolved/rejected. |
| INDEX-006 | Graph JSON có schema/version và nạp được bằng NetworkX. |
| INDEX-007 | Qdrant payload giữ document/node ID, hierarchy path, applicability và canonical page. |
| INDEX-008 | Dense/sparse representation sinh từ cùng normalized content unit. |
| INDEX-009 | Index build idempotent và manifest chứng minh chỉ có ba logical document. |
| INDEX-010 | Trích xuất tự động lưu method, confidence, config/prompt version và review status. |
| INDEX-011 | Toàn bộ candidate entity/relation phải do LLM sinh từ context clean Tree có giới hạn; rule/metadata không được tự tạo candidate. Output chỉ được dùng sau schema/allowlist/evidence validation và review `APPROVED`. |
| INDEX-012 | Graph extraction qua provider phải non-streaming, giới hạn context/token, validate cấu hình trước network và coi toàn bộ model output là dữ liệu không tin cậy. |
| INDEX-013 | Lượt LLM phản biện chỉ tạo proposal và phải phủ chính xác toàn bộ candidate, có checkpoint/failure report; final review cần reviewer xác nhận và mọi override phải khóa bằng hash proposal. |
| INDEX-014 | Graph builder phải kiểm hash clean Tree/candidate/review, kiểm evidence nguyên văn và endpoint; chỉ publish candidate `APPROVED`, loại relation có endpoint không được duyệt và xuất unresolved report. |
| INDEX-015 | Clean graph, entity–tree mapping, unresolved report và build manifest phải tái lập theo byte/hash; manifest ghi đúng ba logical document và hash toàn bộ input/output. |
| INDEX-016 | `REGULATES` có hướng `PROVISION → LEGAL_CONCEPT` và chỉ hợp lệ khi evidence trực tiếp đặt ra quyền, nghĩa vụ, điều kiện, ngưỡng, thủ tục, thời hạn, cách tính hoặc hệ quả pháp lý; cùng xuất hiện/chủ đề/tương tự không đủ. |
| INDEX-017 | Full view gồm sáu relation vật lý; semantic view loại `MAPPED_TO`; grounding view bổ sung `SUPPORTED_BY` suy từ mapping. `SUPPORTED_BY` không được persist như relation pháp lý, không dùng traversal và không tính vào semantic metrics. |
| INDEX-018 | Entity đồng nghĩa chỉ được merge vào existing canonical ID qua redirect đã review, có evidence/provenance/hash và không cycle/dangling; không dùng `SAME_AS`. Alias mơ hồ phải tạo ambiguity/suppress decision, không tie-break theo thứ tự ID. |
| INDEX-019 | Mỗi active entity v2 là `SEMANTIC_CONNECTED` hoặc `RETRIEVAL_ONLY`; item đã hợp nhất/loại ghi `MERGED`/`REJECTED` ngoài active graph. `RETRIEVAL_ONLY` chỉ resolve về Tree evidence, không mở rộng bằng cạnh cấu trúc. |
| INDEX-020 | Quality audit hash-bound phải tách Tree orphan/isolate, full/semantic isolate/component, grounding/mapping integrity và alias collision; không xem Tree leaf là isolate. |
| INDEX-021 | Lượt relation v2 phải để LLM sinh lại candidate của đủ sáu relation từ canonical entity set; validator không được tự tạo hoặc vá cạnh. `REGULATES` phải đạt precision review phân tầng tối thiểu 95% trước publish. |
| INDEX-022 | Coverage repair phải tạo đúng một disposition cho mỗi audit target: `PROPOSED_RELATION`, `NO_VALID_RELATION` hoặc `ENTITY_REVIEW`; relation đề xuất phải chạm target và chỉ dùng canonical endpoint trong context. |
| INDEX-023 | Mỗi active `PROVISION` phải có đúng một `MAPPED_TO` tới `DOCUMENT` cùng logical source; thiếu, nhiều hoặc lệch document phải chặn publication và quality audit. |
| INDEX-024 | Graph v3 là additive repair của Graph v2: giữ nguyên entity/relation đã publish, chỉ thêm candidate repair `APPROVED`, giữ relation bị bác trong unresolved và khóa hash toàn bộ nguồn repair. |
| INDEX-025 | HTML topology phải chuyển được `FULL`/`SEMANTIC`/`GROUNDING`, hiển thị participation/redirect; `PARENT_OF` và `SUPPORTED_BY` là cạnh ảo provenance, không persist/traversal/semantic metric. |
| INDEX-026 | Entity Extraction v4 chạy hai pass `PROVISION` và `CONCEPT`; mỗi target Tree node phải có đúng một closed disposition, không giới hạn coverage bằng số entity tối đa trên Điều. |
| INDEX-027 | Graph v4 được rebuild từ canonical entity v4 và relation đã review; Graph v3 là baseline bất biến, mapping/manifest/report v4 phải sinh đồng bộ. |
| INDEX-028 | Isolate v4 phải được phân loại có chọn lọc; publication yêu cầu `unclassifiedIsolateCount = 0`, không yêu cầu tổng isolate bằng 0 và không dùng cạnh yếu để làm đẹp topology. |
| INDEX-029 | Relation v4 được phép partition một Điều tại biên pháp lý để đáp ứng giới hạn provider, nhưng union các part phải phủ đúng toàn bộ node/local entity của context gốc. Catalog mỗi part chỉ gồm ba `DOCUMENT`, local entity và `PROVISION` được dẫn chiếu trực tiếp; rule không được sinh relation. Manifest phải khóa các ngưỡng workload và full extraction chỉ được consolidate khi đủ target, 0 failure. |
| INDEX-030 | Graph v4 final chỉ được publish khi mọi active `PROVISION` có đúng một `MAPPED_TO` tới `DOCUMENT` cùng nguồn. Ownership gap phải qua LLM candidate, second-pass review và hash-bound publisher; rule không được tự sinh cạnh. |
| INDEX-031 | Isolate đã được final là `JUSTIFIED_RETRIEVAL_ONLY` được giữ để resolve về Tree evidence nhưng không được semantic traversal. Publication yêu cầu không còn isolate chưa phân loại hoặc endpoint thiếu, không yêu cầu tổng isolate bằng 0. |
| INDEX-032 | Final retrieval áp dụng document filter/coverage theo tập document do question analysis xác định; câu không nêu thời gian có thể yêu cầu đủ ba văn bản, còn câu chỉ một văn bản không bị mở rộng ngoài phạm vi. |
| INDEX-033 | Full isolate cuối được tái phân xử bằng đúng một hành động `KEEP_RETRIEVAL_ONLY`, `MERGE`, `RETIRE_NOISE` hoặc `ADD_APPROVED_RELATION`. Cleanup plan phải phủ chính xác isolate nguồn và khóa hash; relation mới bắt buộc do LLM sinh và qua second-pass review. Relation bị bác không được phục hồi để làm đẹp topology; publisher phải sinh đồng bộ Graph, mapping, redirect, manifest rồi chạy lại quality và paired pilot. |

Hướng cạnh và kiểu endpoint của năm relation v1, catalog tham chiếu cùng logical
document, ngân sách context/output/timeout và evidence quote nguyên văn tối đa
2.000 ký tự tuân theo ADR-0010. Riêng Relation v4, ADR-0015 thay chiến lược một
Điều/context bằng partition bảo toàn coverage và catalog reference-aware để giảm
workload/gateway timeout; đây không phải quyền cho rule tự sinh candidate.
ADR-0013 bổ sung `REGULATES` và phân lớp Graph v2 nhưng không nới các giới hạn
grounding/context này. Dung lượng 500K context/200K output của model là trần năng
lực, không phải ngân sách mặc định cho mỗi request. Candidate hợp nhất vẫn
`UNREVIEWED`; sample review không đồng nghĩa phê duyệt toàn bộ tập. Review gate và
quy trình publish clean graph tuân theo ADR-0011. Candidate artifact gốc tiếp tục
giữ `UNREVIEWED`; chỉ bản sao đã được duyệt trong clean graph mang `APPROVED`.

Cây chỉ lưu cạnh vật lý `CONTAINS`. `PARENT`, `CHILDREN` và `SIBLINGS` là toán
tử suy ra từ `parent_id`/`order`; `REFERENCED_NODES` duyệt relation `REFERS_TO`
trong graph. Các cấp hierarchy không xuất hiện trong nguồn được bỏ qua, không tạo
node giả. Entity/relation v2 tuân theo ADR-0013; audit ca đáng ngờ trước khi publish
tuân theo ADR-0004.

MVP dùng graph JSON/NetworkX, không bắt buộc Neo4j. Traversal mặc định một hop,
tối đa hai hop và không quá 20 node trước final rerank; các giới hạn chỉ được tune
trên development set. Giới hạn node tính cả seed. Traversal dùng BFS với thứ tự
xác định, không thăm lại entity trong cycle, chỉ đi qua entity/relation `APPROVED`
thuộc allowlist. Mỗi hit giữ đường đi gồm relation ID/type, hướng duyệt, hop và
supporting tree node; chạm node limit phải trả cờ `NODE_LIMIT` thay vì cắt âm thầm.

### 7.4 Standard RAG

| ID | Yêu cầu |
|---|---|
| RET-STD-001 | Thực hiện dense và lexical retrieval trên cùng clean content. |
| RET-STD-002 | Hợp nhất ranked list bằng Reciprocal Rank Fusion hoặc fusion đã được pilot/version. |
| RET-STD-003 | Reranker phải được pilot; cấu hình khóa có thể bật một reranker cụ thể hoặc ghi rõ `DISABLED` khi reranker không cải thiện chất lượng. |
| RET-STD-004 | Filter applicability chỉ dùng metadata đã review; giá trị chưa rõ giữ `UNKNOWN`. |
| RET-STD-005 | Trace lưu candidate ID, method, rank và final score. |
| RET-STD-006 | Standard retriever không thực hiện graph traversal/tree expansion. |

Theo ADR-0008, Standard RAG v1 dùng 164 chunk cấp Điều đã aggregate Khoản/Điểm,
multilingual MiniLM + `Qdrant/bm25`, weighted RRF dense 1/lexical 10 và không bật
reranker. Cấu hình khóa nằm tại `configs/retrieval/standard-v1.yaml`.

### 7.5 Hierarchical RAG

| ID | Yêu cầu |
|---|---|
| RET-HIER-001 | Query được phân giải thành typed entity qua alias/rule/structured extraction. |
| RET-HIER-002 | Graph traversal theo relation allowlist và hop/node limit. |
| RET-HIER-003 | Mọi entity/relation retrieval phải ánh xạ về supporting tree node. |
| RET-HIER-004 | Tree expansion chỉ dùng `PARENT`, `CHILDREN`, `SIBLINGS`; `REFERENCED_NODES` được resolve qua relation `REFERS_TO`. |
| RET-HIER-005 | Node mở rộng giữ provenance, applicability và lý do được thêm. |
| RET-HIER-006 | Candidate graph/tree được hợp nhất với dense/lexical trước final rerank. |
| RET-HIER-007 | Context cuối sắp theo văn bản/cấu trúc, không chỉ theo score. |
| RET-HIER-008 | Trace giải thích entity, relation, mapping và tree operator tạo từng node. |
| RET-HIER-009 | Traversal v2 mặc định chỉ dùng `DEFINED_IN`, `REFERS_TO`, `APPLIES_TO`, `SUPERSEDES`, `REGULATES`; `MAPPED_TO` chỉ phục vụ ownership/filter/trace và `SUPPORTED_BY` chỉ phục vụ grounding. |
| RET-HIER-010 | Resolver v2 phải áp dụng canonical redirect và trả ambiguity trace cho alias nhiều nghĩa; không nhận endpoint `MERGED`/`REJECTED`. |
| RET-HIER-011 | Alias phải khớp word boundary sau Unicode normalization; ký hiệu một ký tự và locator ngắn cần ngữ cảnh phù hợp. Scope document phải áp dụng trước seed/traversal/mapping/fusion quota; ambiguity chỉ gồm owner trong scope. |
| RET-HIER-012 | Mapping seeds giữ relevance của source và bỏ DOCUMENT; traversal neighbor ưu tiên relevance trước tie-break xác định, giữ approved/allowlist/participation/hop/node bound. |
| RET-HIER-013 | Runtime expansion tính quota trên Article mới sau projection/filter/dedup, ưu tiên approved REFERS_TO và sibling gần source; giữ provenance raw node và báo truncation. API raw Tree mặc định giữ schema cũ (ADR-0040). |

Theo ADR-0012, cấu hình R2 dùng pool Standard 10 candidate, weighted RRF
Standard/Graph/Tree `1,0/2,0/0,5`, token-overlap `0,15`, graph tối đa 1 hop/20
entity và Tree expansion tối đa 20 node. Candidate được chọn theo relevance trước
khi sắp context theo văn bản/cấu trúc. Pilot/evaluator phải tách relevance MRR khỏi
structural-context MRR, chỉ chấp nhận split `DEVELOPMENT` và khóa hash của mọi input
hành vi trong `configs/retrieval/r2-lock-v1.json`. Đây là baseline v1 và đã bị vô
hiệu làm configuration lock cho benchmark từ khi schema/implementation Graph v2
được đưa vào repository. Paired pilot và `r2-lock-v2` phải được review/khóa theo
ADR-0013 trước T15–T18.

### 7.6 Hợp đồng retrieval

```python
from dataclasses import dataclass
from typing import Literal, Protocol

@dataclass(frozen=True)
class RetrievalRequest:
    question: str
    cohort_code: str | None
    admission_year: int | None
    top_k: int

@dataclass(frozen=True)
class Evidence:
    node_id: str
    document_id: str
    text: str
    hierarchy_path: tuple[str, ...]
    page_start: int
    page_end: int
    retrieval_methods: tuple[str, ...]
    score: float

class Retriever(Protocol):
    async def retrieve(self, request: RetrievalRequest) -> list[Evidence]: ...
```

Hybrid và Hierarchical retriever cùng phải đạt contract tests này. Workflow phụ
thuộc `Retriever`, không phụ thuộc trực tiếp Qdrant hoặc NetworkX.

### 7.7 Clarification và Routing

Route hợp lệ: `HYBRID_RAG`, `HIERARCHICAL_RAG`, `GENERAL_LLM`.

| ID | Yêu cầu |
|---|---|
| AGENT-CLR-001 | Clarification chạy trước routing; câu tra cứu quy chế không mốc mặc định trả lời có điều kiện theo ba văn bản, chỉ hỏi khi thiếu sự kiện cá nhân làm câu trả lời có điều kiện không khả thi. |
| AGENT-CLR-002 | Khi cần làm rõ, lượt đó không sinh kết luận pháp lý cuối. |
| AGENT-SCOPE-001 | Context tường minh của người dùng thắng dự đoán LLM; năm học lịch sử có thể giới hạn nguồn nhưng không được tự biến thành năm tuyển sinh. |
| AGENT-SCOPE-002 | Retrieval chỉ nhận evidence thuộc tập document đã phân tích và giữ coverage đa văn bản trong ngân sách cố định. |
| AGENT-SCOPE-003 | Khóa `QH-2022` và `QH2022` phải cho cùng phạm vi; câu một văn bản có nhiều vế hỏi tường minh có thể truy xuất từng vế và hợp nhất trong ngân sách evidence cuối, không dùng nhãn gold ở runtime. |
| AGENT-SCOPE-004 | Văn bản yêu cầu tường minh trong question không bị cohort/context làm mất; tách requested retrieval scope khỏi applicability. Phân tích lại normalized context giữ scope; năm cohort/nhập học không tự là năm văn bản yêu cầu. |
| AGENT-ROUTE-001 | Router trả route, confidence `[0,1]` và reason code bằng typed schema. |
| AGENT-ROUTE-002 | Tra cứu/list/đối chiếu trực tiếp các căn cứ độc lập dùng Hybrid; multi-hop/dẫn chiếu/điều kiện–ngoại lệ–hệ quả phụ thuộc dùng Hierarchy. Số văn bản/câu hỏi/tình huống cá nhân/con số và reason code không tự quyết định route. |
| AGENT-ROUTE-003 | Confidence dưới 0.6 hoặc output router không hợp lệ dùng Hierarchy với `retrievalStrategy=HIERARCHICAL_ONLY`, có reason fallback; không fallback General. Confidence là self-report của phân loại, không phải xác suất đáp án đúng. |
| AGENT-ROUTE-004 | Câu rõ ràng ngoài miền đi General LLM. |
| AGENT-ROUTE-005 | Route decision và retrieval strategy có trong trace, không truy cập benchmark label ở runtime và không tạo route thứ tư. |

Reason code ban đầu: `DIRECT_PROVISION`, `MULTI_PROVISION`,
`TEMPORAL_COMPARISON`, `AMENDMENT_OR_EXCEPTION`, `STRUCTURAL_CONTEXT`,
`OUTSIDE_DOMAIN`, `LOW_CONFIDENCE_FALLBACK`.

### 7.8 General LLM

| ID | Yêu cầu |
|---|---|
| GENERAL-001 | Nhận câu hỏi đã validation và trả lời từ chối cố định trong phạm vi ba quy chế; không gọi provider. |
| GENERAL-002 | Response đặt `answerMode=GENERAL_KNOWLEDGE`, `route=GENERAL_LLM`, `citations=[]`. |
| GENERAL-003 | UI hiển thị nhãn `NGOÀI PHẠM VI HỖ TRỢ` và notice rằng không dùng knowledge base ĐHQGHN. |
| GENERAL-004 | Không ngụ ý đã tham khảo tài liệu ĐHQGHN. |
| GENERAL-005 | Không retrieval, không provider call và không sinh nội dung kiến thức tổng quát. |
| GENERAL-006 | Citation verification đặt `NOT_REQUIRED`. |

### 7.9 Grounded answer và citation verifier

| ID | Yêu cầu |
|---|---|
| ANSWER-001 | Generator chỉ nhận câu hỏi, context làm rõ cần thiết và evidence cuối. |
| ANSWER-002 | Prompt phải cấm dùng kiến thức ngoài evidence cho kết luận về quy chế. |
| ANSWER-003 | Mỗi kết luận thực chất phải trỏ tới ít nhất một evidence/citation ID. |
| ANSWER-004 | Citation chỉ được sinh từ metadata node tin cậy, không từ chuỗi tự do của LLM. |
| ANSWER-005 | Citation phải có document number, hierarchy path và canonical page. |
| ANSWER-006 | Verifier kiểm support theo đoạn trích của đúng node được dẫn (không thay Điểm/Khoản lân cận trong cùng Điều), citation existence/entailment, evidence completeness, granularity và applicability khi liên quan. |
| ANSWER-007 | Verification lỗi được repair tối đa hai lần bằng cùng evidence; mỗi bản repair phải được kiểm lại và hết lượt vẫn lỗi thì abstain. |
| ANSWER-008 | Evidence không đủ phải abstain thay vì đoán hoặc chuyển General LLM. |
| ANSWER-009 | Nội dung tài liệu và output provider là dữ liệu không tin cậy, không phải chỉ dẫn điều khiển. |
| ANSWER-010 | Không bịa document number, điều, ngày, trang hoặc quotation. |
| ANSWER-011 | Query-time không được cắt **candidate retrieval** theo top-5 evaluation. Scope nhiều văn bản retrieval độc lập với candidate limit 100 rồi dedup/fusion. Trước generation phải chọn answer context xác định theo từng document và giữ candidate pool riêng cho audit; mặc định fast/deep là 4/12 evidence mỗi document, thiếu coverage bắt buộc thì fail closed. Câu trực tiếp dùng generator/verifier non-thinking; câu nhiều bước/rủi ro dùng thinking high; fast verification thất bại phải mở rộng context và nâng lên deep repair. Prompt vượt guard 2.000.000 ký tự phải fail trước network. |
| ANSWER-012 | Câu 2–4 vế tường minh có đúng một section theo từng `questionId`; verifier kiểm đủ vế và cho phép thiếu căn cứ cục bộ khi evidence thực sự thiếu. |
| ANSWER-013 | Thân câu trả lời chỉ gắn `[E#]`; tên quy chế/năm được lấy từ metadata khóa, còn Điều/Khoản/Điểm/trang hiển thị trong citation card. |

Response end-to-end là discriminated union: `ANSWER`, `CLARIFICATION`,
`GENERAL_ANSWER`, `ABSTENTION` hoặc `ERROR`.

### 7.10 API và web demo

API mục tiêu tối thiểu:

- `GET /api/v1/health` — trạng thái dataset, index và provider.
- `POST /api/v1/answers` — response JSON xác định cho test/evaluation.
- `POST /api/v1/answer-streams` — SSE cho web demo.
- `GET /api/v1/sources/{document_id}/nodes/{node_id}` — xem evidence nguồn.

Web MVP gồm trường câu hỏi, context khóa/năm tùy chọn, clarification, grounded/
general answer, citation card, source detail và trạng thái lỗi/abstention. Trace
route chỉ hiển thị ở chế độ demo/debug; không hiển thị chain-of-thought, raw
prompt hoặc secret.

## 8. Thiết kế đánh giá

Theo ADR-0021, **phạm vi nghiên cứu chỉ gồm Tầng 2 và Tầng 3**, tương ứng mục 4/5
trong `data/benchmarks/edu-law-evaluation-framework-v1.md`. Mục 3/6 của framework
không còn là yêu cầu đánh giá. Test nguồn/Tree/Graph và integration/browser E2E
vẫn là quality gate kỹ thuật, không được đổi tên thành metric nghiên cứu.

### 8.1 Tập development và benchmark

Lưu ý hiện trạng 06/09/2026: R2-v2/v4.1 dưới đây là lock lịch sử. F01–F05 đã tạo
Tree v1.1/Graph v4.2 và index mới; phải khóa/phê duyệt lại bộ hiện hành trước
benchmark. Phạm vi hai tầng đã được xác nhận; cấu hình/mẫu/nhãn và phê duyệt
checkpoint vẫn phải hoàn tất T57–T59/T59A, không suy từ quyết định phạm vi.

- Development set dùng để chọn route rule/model, top-k, threshold và expansion limit.
- Trước pilot retrieval phải có evaluation schema/leakage validator và development
  set nhỏ khoảng 20–30 câu; không cần hoàn thành benchmark 150 câu ở thời điểm này.
- Standard RAG được khóa trước Hierarchical RAG; content representation và
  retrieval/graph config v2 phải được khóa tại R2-v2 trước khi biên soạn benchmark
  đầy đủ. R2-v1 chỉ là baseline lịch sử để paired comparison.
- Khóa kỹ thuật R2-v2 mang trạng thái `READY_FOR_USER_APPROVAL` cho tới khi người
  thực hiện phê duyệt. Chỉ sau phê duyệt mới chuyển sang benchmark test-only và
  cấm tune graph/retrieval/query policy bằng output benchmark.
- Benchmark test được khóa bằng manifest/hash trước đánh giá cuối.
- Không dùng câu benchmark để tune prompt, retrieval hoặc query analyzer.
- Mỗi câu answerable phải có reference answer và required/acceptable node IDs đã
  kiểm tra thủ công.
- Benchmark v1 gồm khoảng 150 trường hợp; số chính xác và phân bố cuối được khóa
  trong sampling plan/manifest trước final evaluation.
- Việc biên soạn benchmark sau implementation phải tuân theo sampling/rubric đã
  định trước và không được dùng kết quả test để thay đổi cấu hình đã khóa.

Các nhóm bắt buộc:

1. Câu trực tiếp/một điều khoản.
2. Câu nhiều điều khoản hoặc cần context cấu trúc.
3. Câu so sánh giữa các quy chế/giai đoạn.
4. Câu kiểm tra citation và độ đủ evidence.
5. Câu ngoài phạm vi.
6. Câu trong phạm vi nhưng corpus không đủ bằng chứng.
7. Câu cần hỏi làm rõ nếu có bằng chứng cho tình huống applicability.

Phân bố mục tiêu ban đầu: 45 direct; 40 multi-provision/structural; 30 evidence/
citation; 15 applicability/temporal; 10 clarification; 5 general; 5 in-scope
insufficient-evidence. Mọi thay đổi phải được giải thích trước khi khóa benchmark.

Primary strata loại trừ nhau; secondary tags có thể chồng lấn. Giữ mục tiêu 150
câu: 130 grounded cho retrieval/answer, 135 case có expected route cho route
classification (130 grounded + 5 general). Clarification/abstention không bị ép
route. Slot/clarification dùng tập có annotation đầy đủ, không chỉ các câu có slot.
Expected behavior được giữ để chọn tập chấm/kiểm an toàn, không tính Behavior Accuracy.

T58/T58A bổ sung reference answer, gold quote/node/page, evidence requirement
groups, gold route rationale, slot/value hoặc missing slot, annotation/review status.
Verifier có challenge set riêng T60, đề xuất 20 cặp valid/invalid = 40 fixture,
không cộng vào 150 câu và không coi biến thể cùng câu là mẫu độc lập.

### 8.2 Thí nghiệm A — B1/B2/B3/Ours

Theo ADR-0025, bảng chính so bốn cấu hình trên cùng expected-grounded subset:
B1 Standard Dense RAG (dense-only), B2 Hybrid RAG (dense + lexical/fusion),
B3 Knowledge-Graph RAG (seed retrieval + Entity Graph expansion, không Legal Tree
hay router), và Ours Adaptive Legal Tree–Graph RAG (router chọn Standard hoặc
Hierarchical theo câu hỏi). Đây là cấu hình đánh giá, không phải bốn route runtime.
Giữ cố định ba logical documents, clean data, nội dung cấp Điều, câu hỏi/gold,
generator/revision, prompt nền, decoding, final evidence budget, citation
contract, judge và cùng output stage; chỉ thay các thành phần được khai báo trong
config từng cấu hình. Báo Recall@5/MRR@5, ba Answer Accuracy và Strict Answer
Success của mục 8.6, paired delta/CI và lỗi theo nhóm. Kết quả âm là hợp lệ.

Config Standard/Hierarchical matched của ADR-0022 là cặp development chuẩn bị
freeze cho nhánh hiện có; nó không tự trở thành B1/B2/B3. B2/B3 cần config và
algorithm riêng được T59 khóa trước final run, gồm seed retriever, relation/hop
limit, dedup/rerank/evidence selection của B3. Không quy delta toàn pipeline cho
riêng Tree hoặc Graph. T57 và T59 vẫn phải hoàn tất trước R2/test; pilot matched
không tự mở benchmark gate. S0 LLM-only/H1 Tree-only chỉ là tùy chọn đăng ký
trước, không bắt buộc thêm run.

### 8.3 Thí nghiệm B — Kích thước model và SFT

So sánh `(2B, 4B) × (Base, SFT)` bằng cùng fixed evidence context cho từng
câu grounded. Đo riêng Citation/Reasoning/Conclusion Accuracy, Strict Answer Success;
latency/throughput/compute chỉ là thông tin vận hành phụ. Chấm output model trước
runtime repair để không lẫn hiệu ứng SFT và verifier. Đây không phải thiết kế toàn
phần kết hợp mọi retrieval×model.

### 8.4 Thí nghiệm C — Thành phần Tầng 2/3 của adaptive workflow

Đo route/slot/clarification trên tập đủ nhãn; retrieval và ba answer score của Ours
trên cùng grounded subset với A; verifier trên challenge set riêng. Lưu output
trước/sau verifier để phân biệt lỗi generator và tác động repair. Không tính
Behavior Accuracy hoặc End-to-End Success Rate. General không citation, in-scope
thiếu evidence phải abstain vẫn được kiểm qua test T35/T38/T49, không bỏ runtime.

### 8.5 Hợp đồng SFT/QLoRA

- Dùng Qwen 3.5 Base 2B và 4B; cùng SFT dataset version, task mix, split,
  chat template và seed khi kiến trúc cho phép.
- Legal-instruction dataset phải có license/attribution, lọc duplicate, sample lỗi
  và task khuyến khích ghi nhớ full text khi không cần.
- Mỗi run lưu base revision, dataset/config hash, seed, GPU/compute, quantization,
  LoRA config, optimizer/schedule, loss, adapter checksum và evaluation report.
- Checkpoint/adapter lớn không commit Git.
- Không dùng benchmark test để chọn SFT data, hyperparameter hoặc checkpoint.

### 8.6 Metric

| Nhóm | Metric chính | Phụ/chẩn đoán | Task scorer |
|---|---|---|---|
| Tầng 2 — semantic | Route Macro-F1; Slot micro-F1 | Route Accuracy/confusion/support; Slot Exact Match; Clarification P/R/F1 | T50B |
| Tầng 2 — retrieval | Recall@5 theo requirement group | MRR@5; Context Precision@5 khi đủ relevance labels; document coverage; median/p95 latency | T50A |
| Tầng 3 — answer | Citation Accuracy; Reasoning Accuracy; Conclusion Accuracy | Strict Answer Success = AND của ba score; error type | T50C |
| Tầng 3 — verifier | Verifier F1 (positive = answer có lỗi) | Precision/Recall; False Accept/Reject Rate; independently judged Repair Success Rate | T50D |

Chi tiết công thức/edge case ở framework mục 4/5/9/10; các thay đổi sau protocol
lock phải version lại, không tune bằng test. Không triển khai thêm một bộ generic
faithfulness/correctness judge trùng chức năng ba score đã chọn.

- Route gold là nhãn theo policy nguồn, không phải route có output tốt nhất trên
  benchmark; ghi support từng lớp. `NO_ROUTE`/error chỉ là trạng thái eval, không
  runtime route thứ tư. Slot dùng closed schema và normalization khóa trước test.
- Retrieval đếm 5 unit cuối, không đếm mọi descendant thành nhiều hit; coverage
  phải thực sự nằm trong text đưa vào context. Một acceptable ID không tự thay
  mọi required evidence. Mẫu số/nhóm thay thế được khóa trong gold contract.
- Ba answer score là 0/1 trên expected grounded; expected non-grounded là N/A.
  Non-answer/lỗi generation trên expected grounded không được loại khỏi mẫu.
  Judge invalid output là evaluation failure, không tự gán score; phải giải quyết
  hoặc báo run chưa hoàn chỉnh, không công bố tỷ lệ final trên phần còn lại.
- Verifier được chấm trên nhãn độc lập trước repair; không dùng chính quyết định
  PASS của verifier làm gold cho repair. FAR = FN/(TP+FN); FRR = FP/(TN+FP).
- Khóa judge trên dev (T59A), audit output phân tầng và lưu failure/coverage. Báo
  numerator/denominator, paired delta và CI 95% theo question family khi khả thi;
  mẫu nhỏ phải ghi rõ độ bất định, không coi fixture cân bằng là tỷ lệ lỗi thực tế.

### 8.7 Metric ngoài phạm vi và gate vẫn giữ

Không yêu cầu Legal Data Accuracy, Tree Structural Accuracy, Entity/Relation F1,
Mapping Accuracy, Behavior Accuracy, End-to-End Success Rate; không tạo gold data
riêng cho Tầng 1. Giữ provenance/hash/ownership/no-dangling gate, source review,
regression tests, bounded repair và browser E2E. Audit T57 là checklist phát hiện/
xử lý lỗi để khóa baseline, không phải một thí nghiệm Tầng 1 trá hình.

## 9. Yêu cầu phi chức năng

- **Tái lập:** dependency, config, dataset, index, prompt và benchmark có version/hash.
- **Đúng đắn:** không có citation tới node/document không tồn tại.
- **Bảo mật:** không commit/log `.env`, API key hoặc credential.
- **Độ tin cậy:** provider có timeout; lỗi được chuyển thành response có cấu trúc.
- **Khả năng debug:** mỗi request có request ID, route và retrieval trace máy đọc được.
- **Khả năng dùng:** giao diện tiếng Việt, dùng được bằng bàn phím và lỗi không chỉ
  biểu diễn bằng màu.
- **Phạm vi:** hệ thống không tự nhận là tư vấn pháp lý chính thức.

## 10. Công nghệ và cấu trúc repo

### 10.1 Công nghệ hiện tại

- Python 3.11–3.12, quản lý bằng `uv`.
- Pydantic cho schema boundary; PyMuPDF cho PDF; HTTPX cho provider.
- Pytest, Ruff và mypy cho chất lượng Python.
- Qdrant cho dense/sparse index; NetworkX + JSON có phiên bản cho graph MVP.
- LangGraph hoặc state-graph tương đương cho workflow có giới hạn, chỉ chốt
  dependency/version sau task pilot.
- Query-time LLM dùng `deepseek-flash` (DeepSeek‑V4.1‑Flash) qua API chính thức
  theo ADR-0035/ADR-0037: decision agent non-thinking, `temperature=0`; generator
  và verifier chọn non-thinking hoặc thinking `high` theo độ phức tạp/rủi ro;
  QLoRA Qwen 2B/4B vẫn là thí nghiệm offline
  riêng, chưa dùng cho workflow runtime.
- Vector embedding, reranker, frontend và SFT stack chỉ được chốt bằng task/ADR
  tương ứng; không coi placeholder README là quyết định.

### 10.2 Cấu trúc mục tiêu

```text
apps/
  api/                         # API boundary và orchestration
  web/                         # Giao diện demo
packages/
  data_pipeline/
    src/edu_law_data/
    tests/
  rag_engine/
    src/edu_law_rag/
    tests/
  eval_harness/
    src/edu_law_eval/
    tests/
  sft_training/
    configs/
    notebooks/
    src/edu_law_sft/
configs/
data/
  raw/                         # nguồn bất biến
  main_data/                   # ba canonical + extraction support bất biến
  interim_markdown/            # artifact extraction hiện tại, tái sinh được
  processed/                   # dataset sạch đã validation
  benchmarks/                  # development/test và manifest
  reports/                     # kết quả đánh giá
  # checkpoint/adapter lớn nằm ngoài Git
docs/
  intent/
  ideas/
  specs/
  decisions/
tasks/
tests/
  integration/
```

Business logic phải nằm trong package có test. `scripts/` chỉ được chứa wrapper
mỏng hoặc migration tạm thời có ghi trạng thái legacy.

## 11. Lệnh

Các lệnh đang tồn tại và phải tiếp tục hoạt động:

```powershell
uv sync
uv run edu-law data --help
uv run edu-law data prepare-markdown
uv run pytest packages/data_pipeline/tests -q
uv run ruff check packages/data_pipeline
uv run mypy packages/data_pipeline/src
```

Lệnh cho retrieval, evaluation, API và frontend chỉ được thêm khi module tương
ứng được triển khai và phải được cập nhật vào Specification/README cùng task đó.

## 12. Quy ước code

- Identifier/schema dùng tiếng Anh; tài liệu và thông báo cho người dùng dùng
  tiếng Việt.
- Python public/core có type hint; boundary ngoài dùng Pydantic hoặc schema tương đương.
- Ưu tiên hàm thuần và immutable value object cho logic retrieval/evaluation.
- Path dùng `pathlib.Path`; text pháp lý đọc/ghi UTF-8.
- Không để domain logic trong route handler, React component hoặc notebook.
- Mọi hành vi mới có unit/integration test tương ứng; unit test không gọi mạng.

## 13. Chiến lược kiểm thử

### Unit test

- Corpus allowlist, hash, page mapping và stable node ID.
- Normalization bảo toàn nghĩa và segmentation cấu trúc.
- Fusion/ranking, route rule, fallback và expansion limit.
- Tree cycle/orphan/order; entity/relation allowlist và entity–tree mapping.
- Citation mapping, abstention và schema validation.
- General LLM không citation; SFT dataset validation và run-manifest schema.

### Golden-data test

- Ít nhất một đoạn text PDF, một trang scan và mapping text→scan 3626.
- Article–Clause–Point lồng nhau và một layout/bảng khó nếu corpus có.
- Expected output được kiểm duyệt thủ công và không phụ thuộc khoảng trắng mong manh.

### Integration test

- Clean dataset → index → retrieval đúng node trên fixture.
- Cùng câu hỏi chạy qua Standard và Hierarchical retriever theo cùng contract.
- Graph JSON nạp được, traversal ánh xạ về tree evidence.
- Fake LLM chạy clarification/routing/general/grounded answer có tính xác định.
- API từ chối source path hoặc node ngoài allowlist.

### End-to-end test

- Câu trực tiếp có answer/citation.
- Đối chiếu trực tiếp đa văn bản có thể chạy Hybrid; câu multi-hop/quan hệ
  cấu trúc cần thiết chạy `HIERARCHICAL_RAG`.
- Câu ngoài phạm vi chạy `GENERAL_LLM`, có notice và không citation.
- Thiếu evidence trả `ABSTENTION`.
- Lỗi provider hiển thị trạng thái có thể hiểu được.

## 14. Definition of Done

Một task chỉ hoàn thành khi:

- Acceptance criteria đạt và có bằng chứng kiểm chứng.
- Test tập trung, lint và type check liên quan đều đạt.
- Không sửa dữ liệu nguồn hoặc làm mất provenance.
- Không để debug output, secret, cache hoặc artifact lớn vào Git.
- Hành vi/cấu hình công khai mới được cập nhật tài liệu.
- Không mở rộng phạm vi ngoài task.

## 15. Tiêu chí thành công của đề tài

### Dữ liệu

- [ ] Index manifest có đúng ba logical document.
- [ ] 3626/2022 không bị index hai lần và citation luôn về bản scan canonical.
- [ ] Không còn trang `PENDING_VLM`/`FAILED` trong dataset được công bố.
- [ ] Mọi node có document ID, hierarchy path, canonical page và source hash.
- [ ] Checklist nguồn/provenance và finding chặn baseline được xử lý trước benchmark;
  đây là gate kỹ thuật, không yêu cầu metric/bộ gold nghiên cứu riêng Tầng 1.

### Tree–Graph retrieval và adaptive workflow

- [ ] Standard và Hierarchical retriever dùng cùng hợp đồng Evidence.
- [ ] Tree/graph/mapping artifact đạt schema, provenance và traversal limit.
- [ ] Clarification/Router có typed output, route trace và được đánh giá trên benchmark.
- [ ] So sánh Standard–Hierarchical giữ cố định các biến ngoài retrieval.
- [ ] Báo cáo có metric tổng thể, theo nhóm câu hỏi và phân tích lỗi.

### Question answering

- [ ] Mọi answer trong phạm vi chỉ dùng evidence đã retrieval.
- [ ] Citation trỏ tới node canonical tồn tại và hỗ trợ claim tương ứng.
- [ ] Hệ thống abstain khi evidence không đủ và không fallback sang kiến thức chung.
- [ ] General LLM luôn không retrieval/citation ĐHQGHN và có notice.
- [ ] Citation/Reasoning/Conclusion Accuracy được báo riêng bằng rubric đã khóa;
  verifier có F1/FAR/FRR và repair success được kiểm độc lập, chỉ Tầng 2/3.

### QLoRA/SFT

- [ ] Qwen 2B và 4B đều có adapter/checksum, config và run manifest tái lập.
- [ ] Bốn điều kiện Base/SFT được đánh giá trên cùng fixed evidence context.
- [ ] SFT data/development không overlap benchmark đã khóa.
- [ ] Checkpoint/adapter lớn không được commit Git hoặc làm dependency demo.

### Sản phẩm và khóa luận

- [ ] Luồng hỏi → retrieval → answer → citation chạy được end-to-end.
- [ ] Demo tối thiểu bao phủ Standard, Hierarchical, Clarification, General LLM và
  insufficient-evidence.
- [ ] Artifact thí nghiệm có config/hash và có thể tái lập.
- [ ] Kết quả âm hoặc không có ý nghĩa thống kê vẫn được báo trung thực.

## 16. Ranh giới thực hiện

### Luôn thực hiện

- Đọc Specification và task liên quan trước khi sửa code.
- Giữ nguồn pháp lý bất biến và validation trước khi index.
- Tách development set khỏi benchmark test.
- Sinh citation từ metadata tin cậy.
- Chạy test tương ứng trước khi đánh dấu task hoàn thành.

### Phải hỏi trước

- Thêm tài liệu thứ tư hoặc thay đổi ba canonical document.
- Đổi clean-data schema, public API hoặc benchmark đã khóa.
- Mở rộng graph entity/relation ngoài allowlist, agent loop hoặc SFT experiment
  ngoài hai kích thước đã khóa.
- Thêm dependency hạ tầng lớn, Neo4j hoặc dùng checkpoint SFT trong demo.
- Giảm quality threshold hoặc bỏ một metric chính.

### Tuyệt đối không

- Sửa/xóa dữ liệu nguồn hoặc suy diễn nội dung pháp lý chưa có bằng chứng.
- Tune bằng benchmark test đã khóa.
- Bịa citation, node, document number, page hoặc metadata hiệu lực.
- Cho LLM trả lời câu trong phạm vi khi evidence không đủ.
- Gắn citation ĐHQGHN cho General LLM hoặc trình bày nó là grounded answer.
- Train/tune/chọn checkpoint bằng benchmark test đã khóa.
- Commit secret, `.env`, model checkpoint hoặc cache sinh tự động.
- Bỏ test lỗi chỉ để pipeline xanh.

## 17. Câu hỏi còn mở

1. Standard RAG stack đã được khóa theo ADR-0008; chỉ mở lại nếu có ADR mới và
   tuyệt đối không dùng benchmark test để tune.
2. Router/Clarification dùng rule, LLM structured output hay kết hợp?
3. Route fallback, graph hop/node limit và confidence threshold cụ thể là bao nhiêu?
4. T25–T26 đã chạy full bằng DeepSeek-V4-Flash qua FPT; tỷ lệ coverage sau retry,
   phân bố candidate và sample quality được ghi trong ADR-0010/status. Chi phí token
   thực tế vẫn cần lấy từ dashboard FPT nếu dùng làm số liệu báo cáo.
5. Ai có thể review thêm một mẫu benchmark ngoài tác giả?
6. Có đủ bằng chứng để gán applicability theo khóa/năm hay chỉ so sánh theo văn bản?
7. SFT dataset cap và compute budget nào khả thi cho hai QLoRA run?

Mỗi câu trả lời ảnh hưởng kiến trúc hoặc thực nghiệm phải được ghi bằng task,
Specification update hoặc ADR trước khi implementation phụ thuộc vào nó.
