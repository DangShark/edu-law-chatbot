# V5 smoke continuation — đo đủ10slots, gate chưa đạt

13/10/2026; user duyệt ADR0082. **MEASUREMENT_COMPLETE / TECHNICAL_GATE_FAIL**.
Không gọi judge, không mở development200/fixed12, không promote experimental flags.

## Kết quả và lineage

Giữ original4slots/20calls bất biến. Run nối
`tmp/t117/v5-smoke-continuation-20261013` chỉ6NOT_RUNslots,37calls mới21–57,
khôngwholecaseretry. Combined10rows,57physicalQwenattempts,678.370totaltokens,
DeepSeek0. HTTP/providererrors0;4role-output validation failures. Original8h
deadline/cap320 được carry, không reset. New302inputhashes/coreparityPASS;
old/new4harness/generated-file changes ghi trongmanifest. Đây là segmented
freeze có userapproval, không đổi originalFAIL thành same-freezePASS.

| Case | Method | Final outcome | Calls | Time | Technical issue |
|---|---|---|---:|---:|---|
| pilot-002 | B1_DENSE | ANSWER | 5 | 30,785s | none |
| pilot-002 | B2_HYBRID | ANSWER | 5 | 27,718s | none |
| pilot-002 | B3_GRAPH | ANSWER | 5 | 29,258s | none |
| pilot-002 | ADAPTIVE | ANSWER | 5 | 24,241s | none; realweb/API/SSE |
| pilot-146 | B1_DENSE | ANSWER | 4 | 26,722s | none |
| pilot-146 | B2_HYBRID | ABSTENTION | 10 | 44,758s | parsed semanticFAIL, diagnostic |
| pilot-146 | B3_GRAPH | ABSTENTION | 7 | 22,142s | two coverage index validation failures |
| pilot-146 | ADAPTIVE | ANSWER | 6 | 47,845s | one verification role INVALID_JSON |
| pilot-019 | ADAPTIVE | ANSWER | 8 | 49,033s | coverage index error + wrong behavior |
| outside-scope-v5 | ADAPTIVE | GENERAL_ANSWER | 2 | 2,422s | refusal đúng phạm vi |

Native identities DENSE_ONLY/DENSE_BM25_RRF/ENTITY_GRAPH_TRAVERSAL được giữ;
routeHYBRID_RAG của nativeworkflow là transport label, không phải nativeGraph
đổi thànhHybrid. ActualAdaptive router:pilot-002Hybrid;pilot-146/019Hierarchy;
weatherGENERAL. Câu ngoài phạm vi từ chối, không bịa weather hoặccitation.

## Failure taxonomy từ saved trace/source, không tuning theo output

### 1. Coverage bookkeeping — structural/model-output contract

3failures ở `documentCoverage.claimIndices`:B3pilot-146 generation và
repair_generation;Adaptivepilot-019generation. JSON transport đã về200; server
bắt liên kết zero-based claim/document không hợp contract. Không hạ guard hoặc
thay gold để lấy PASS. `workflow/document_coverage.py` có
`derive_document_coverage` thuần từ validatedcitationownership, nhưng profile
v5LEGACY không bật server-owned mode. Hiện runtime gắn lựa chọn đó với development
source-review profile; **không bật R1 thất bại chỉ để dùng coverage bookkeeping**.
Nếu tách cấu hình metadata-only cần contract/controls/freeze riêng, semantic
verification/citation/required-document gates giữ nguyên.

### 2. Holistic reviewer output — role validation, không API transport lỗi

Adaptivepilot-146 có verification attempt2 `INVALID_JSON`, sau đó finalANSWER/
verifierPASS. Trace chứng minh có rejection rồi recovery, không đủ để gọi đó là
upstreamHTTPbadJSON. Theo approvedsmokegate, recovery không xóa error. Cần replay
exact request/output/schema để phân biệt parser/schema/evidenceAudit ordering;
không tự sửa bằng tăng attempts hoặc bổ sung thinking trong batch đã freeze.

### 3. Clarification/application — lỗi nội dung đã tìm được nguồn

pilot-019 hỏi cá nhân với GPA tích lũy1,35, chưa nêu khóa/năm học/tiêu chí đơn vị.
Call48 initialclarifier hỏi PROGRAM nhưng nêu ví dụ ngànhKỹthuật/Kinhtế/Yhọc,
trái nghĩa slotPROGRAM trongprompt (loại chương trình, không phải ngành).
Call51 post-retrieval trả requiredfalse/answerableConditionallyfalse. Generator
sau đó kết luận không cảnh báo với tất cả3quychế; local/holisticverifierPASS.

**Source adjudication sơ bộ USER_DELEGATED_AI, khôngHUMAN_REVIEWED:** kết luận
chắc chắn này không được các nguồn đã dẫn hỗ trợ. Saved/canonical2014Điều41(1)(a)
và2022Điều44(1)(a) có các ngưỡng1,20/1,40/1,60/1,80 theo năm học;1,35 thấp hơn
các ngưỡng từ năm thứhai. Còn các tiêu chí theoGPAhọc kỳ/tín chỉF vàquyền chọn
tiêu chí của đơn vị. Saved2010Điều49(1) dùng GPAhọc kỳ, không thay được bằng
GPA tích lũy. Đây là nguồn có mặt nhưng interpretation/applicability sai, không
phải chứng minh thiếuretrieval hoặc thiếucorpus. Không sửa gold300 hoặc gọi
verifierPASS là legalcorrectness. Chưa gán officialjudgescores/CIs từ reviewnày.

### 4. Parsed semantic abstention và retrieval — không gộp cùng lỗi

B2pilot-146 Recall@5/finalcontextrecall1 nhưng bị holisticFAIL vì
`UNCOVERED_RELEVANT_EVIDENCE:E22` qua cảfirst/repair. E22 là2022Điều47(1) về
thành lập Hội đồng/lịch xét/thời hạn cấp bằng. Cần adjudicate phạm vi câu hỏi
điều kiện chương trình thứhai trước khi gọi verdict là false-reject; không ép
verifierPASS chỉ vìretrievalscore1.

B3pilot-146 Recall@5/finalcontextrecall0,5 (1/2groups): có căn cứ thiếu thật
trongcontextselected, đồng thời cócontractfailures. Adaptivepilot-146 Recall@5
0,5 nhưng finalcontextrecall1: candidate/selection/ordering khác nhau; chưa thể
quy điểm thấp cho router hoặc toàn graph. Native/Adaptive units khác nhau nhưv5
đãghi;2groundedquestions không là phép so sánh tổng quát hay held-out superiority.

## Verification/immutable receipts

TDD RED→GREEN4continuationtests,26focusedPASS/root2165PASS/1existingwarning,
RuffPASS/mypy218PASS; postfinal hash-case test4PASS. ExistinguppercaseSHA được
so case-insensitive như guardgốc; khác hash thật/core drift vẫnreject.
Weblint/typecheck/build trước smokePASS. Original20START/FINISH +new37START/
FINISH, noorphans/noreset. Source300/Tree/Graph/Mapping/protocol/oldreport nguyên.

| New artifact | SHA-256 |
|---|---|
| combined-report.json | `cad268ab264d26acd39b78bb09e996f8a615a3dc9ffdd6dbfd98696b1cde1e56` |
| combined-cases.jsonl | `a1e113c25ed33c995deaac61736c39da91174e50bdb72807df99d4f37462a9cf` |
| attempts.jsonl | `9370d3ad0c18b40535f053cfb266c7ef67cc1445ede50c65e46256b4ba51a2ff` |
| manifest.json | `7c7a38763a91e57fffa906202e28372dccb5898049af12d303dee3b83134e750` |

## Disposition

Smoke execution/receipts đãcomplete; T109H2/T115D readiness vẫnNOT_ACCEPTED,
T109/T116qualityOPEN. Giữ4invalidattempts vàwrongbehavior trong denominator;
không dùng263calls capcòn lại cho prompt sweep/retry. B2b development/judge/fixed
evidence bịchặn bởigate v5. Bước tiếp là offline replay/contract design cho
coverage bookkeeping và propagation thiếu dữ kiện; tách đúng metadata-only
khỏi R1 và giữ shared behavior cảbaselines. T118review scopeE22/T119ordering
chuẩn bị từ savedtraces, không vội đổi graph/router hoặc bật feature chưa đạt.
