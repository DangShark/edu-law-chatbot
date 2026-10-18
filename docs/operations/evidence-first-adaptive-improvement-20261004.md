# T84 — Cải tiến Adaptive theo độ đầy đủ căn cứ

Ngày 04/10/2026. **COMPLETE_WITH_LIMITATIONS: retrieval live/audit, generation
coverage, suite và bốn answer smoke đã hoàn tất; GPU đã dừng.** [Plan](../../tasks/evidence-first-adaptive-improvement-plan.md),
[ADR-0053](../decisions/0053-evidence-first-adaptive-retrieval.md).

**Audit hardcode/overfit:** có regex và ngưỡng theo miền, phát triển bằng pilot
đã xem; chưa chứng minh tổng quát hóa. Đã tái hiện lỗi phủ định làm bypass
clarification, chưa sửa trong audit. [Phạm vi kiểm, finding và hướng khắc phục](hardcode-overfit-audit-20261004.md).

## Vì sao Adaptive thua Hybrid trong run trước

Mục tiêu là căn cứ thực sự nằm trong context để trả lời, không phải số candidate
đã tìm thấy. Audit T83 chỉ ra nhiều căn cứ có trong candidate union nhưng bị
selection loại; retrieval tốt ở tầng candidate chưa giúp generator.

| Nguyên nhân đã kiểm chứng | Sửa trong T84 |
| --- | --- |
| 5 câu tra cứu bị clarification chặn; không có context để trả lời | Phân biệt rule lookup, xét riêng điều kiện và áp dụng toàn hồ sơ cá nhân; giữ gate cho trường hợp cuối |
| BookRAG budget gồm JSON/provenance, Hybrid chỉ tính text; metadata chiếm khoảng 73% JSON BookRAG trước | Cùng budget 36.000 UTF-8 text bytes; metadata vẫn giữ để audit/citation |
| Cắt top POINT/partial family làm rơi ngưỡng, ngoại lệ hoặc điều kiện trong khoản | Chọn nguyên CLAUSE + toàn POINT; nhóm không vừa budget phải defer, không giả là đủ |
| ARTICLE heading đứng trước direct proof, làm top-5 và MRR thấp | Relevance của proof trước support heading; supporting ancestors thêm sau proof |
| Một số family liên quan bị dense/graph bỏ qua | Union lexical family candidates có overlap dương, trong scope, với dense/PPR; không chạy cả Hybrid thường trực |
| JSON lỗi/schema hoặc low confidence bị gộp thành fallback | Guided schema riêng từng role, trace nguyên nhân fallback chuẩn hóa |
| Phép chấm whole-substring bỏ sót khoản có lead/POINT/tail; heading ARTICLE có thể bị credit như toàn điều | Protocol 2.2 kiểm whole excerpt hoặc đầy đủ source fragments trong cùng document |

Chi tiết case/trace trước: [audit T83](retrieval-hybrid-gap-diagnosis-20261004.md).
Không kết luận mọi lỗi đều thuộc router hoặc cứ chuyển sang BookRAG sẽ tốt hơn.

## Luồng đã triển khai

```mermaid
flowchart TD
    Q[Câu hỏi và context] --> I[Phân tích phạm vi và intent]
    I --> C{Thiếu dữ kiện thực sự?}
    C -->|Có| A[Hỏi làm rõ]
    C -->|Không| R[LLM router]
    R --> H[Hybrid dense + BM25 + RRF]
    R --> B[BookRAG planner + dense/PPR/lexical family]
    H --> S[Selection theo phạm vi và budget]
    B --> F[Atomic family + canonical source order]
    F --> S
    S --> D[Kiểm document/structure; escalation có giới hạn]
    D --> G[Generator với selected evidence và documentCoverage]
    G --> V[Verifier và citation]
    V --> O[Trả lời có căn cứ hoặc abstain]
```

Router và planner chỉ nhận question/context cho role của mình. Evidence lưu trong
RAM theo lượt; generator/verifier gọi request riêng. Context tổng nhiều calls
không phải context của một request. Budget trên là byte text retrieval, không
phải tổng tokens hoặc toàn serialized prompt. Guided schemas không thay thế
validator/citation guard. Runtime không nhận đáp án hoặc nhãn evidence gold để
quyết định retrieval/generation. Harness nhúng caseId trong request_id phục vụ
đối soát; ID này không vào prompt hoặc logic chọn nhánh đã rà.

Chưa bổ sung một semantic sufficiency gate theo từng facet: document coverage
và atomic family không chứng minh đã tìm mọi căn cứ cho mọi ý câu hỏi. Đây là
giới hạn cần xem bằng trace và evaluation, không diễn giải READY là legal PASS.

## Protocol và baseline trước sửa

181 grounded cases từ `gold-pilot-200-candidates.json`, SHA-256
`633ed378e2c014ad480e311983c18a1d4c0ba9475259f8a76e6f56a2b8488df8`.
19 behavior cases không nằm trong yêu cầu đo retrieval này. Các labels vẫn là
CANDIDATE_UNREVIEWED và pilot đã dùng debug là development, chưa là held-out gold.

Artifact T82/T83 giữ nguyên. Public offline rescore kiểm nguồn/config hashes,
khôi phục Hybrid text từ canonical source với byte count khớp và chấm tất cả
selected contexts bằng **2.2-fragment-visible-context**. Không gọi model/network.
Chỉ credit toàn node nếu text chứa whole canonical excerpt hoặc tất cả source
fragments; thiếu một fragment không được credit. Fragment có thể nằm ở nhiều
units trong cùng document. Không mượn fragment từ document khác.

| Trước sửa, chấm lại 2.2 | Recall@5 | MRR@5 | finalContextRecall |
| --- | ---: | ---: | ---: |
| Hybrid-only | 0,887201 | 0,832044 | 0,947744 |
| BookRAG-only | 0,568738 | 0,281492 | 0,936234 |
| Adaptive qua router | 0,745764 | 0,648343 | 0,927486 |

Số lịch sử 2.1 không dùng so trực tiếp với T84. finalContextRecall đo độ phủ
nhóm căn cứ, không phải tỷ lệ câu trả lời đúng. Top-5 tính evidence units thực
sự: Hybrid có thể là toàn ARTICLE, BookRAG là grouped CLAUSE; độ hạt vẫn khác.
Precision INCOMPLETE vì chưa có đầy đủ labels âm. Không kết luận thắng GraphRAG
nếu chưa chạy Graph baseline matched cùng protocol.

## Kết quả sau sửa: đủ 181 câu ở mỗi biến thể

Chạy production Qwen trên Modal, question/context rỗng → router chọn nhánh
thực tế ở Adaptive. Cùng protocol 2.2 trước/sau, không chọn nhánh theo gold.

| Sau sửa | Recall@5 | MRR@5 | finalContextRecall | Câu đủ mọi nhóm căn cứ |
| --- | ---: | ---: | ---: | ---: |
| Hybrid-only | 0,887201 | 0,832044 | 0,947744 | 164/181 |
| BookRAG-only, planner LLM thật | 0,918738 | 0,840700 | 0,987339 | 178/181 |
| Adaptive qua router thật | **0,912063** | **0,857182** | **0,979052** | **175/181** |

Adaptive cao hơn Hybrid về độ phủ cuối **3,1308 điểm phần trăm**: 12 câu tốt
hơn, 0 câu kém hơn, 169 hòa. Recall@5 hơn 2,4862 điểm (12 thắng/5 thua/164 hòa),
MRR@5 hơn 2,5138 điểm (16 thắng/12 thua/153 hòa). Đây là kết quả trên pilot
development, chưa là bằng chứng vượt baseline trên held-out hoặc legal accuracy.

So với chính Adaptive trước sửa theo cùng 2.2: finalContextRecall tăng từ
0,927486 lên 0,979052 (**+5,1565 điểm phần trăm**); câu đủ mọi nhóm tăng
164 lên 175. BookRAG tăng 165 lên 178 câu đủ nhóm; final recall +5,1105 điểm.
Không có câu nào giảm final recall so với artifact trước ở mỗi biến thể.
Hybrid text/ordered node IDs của cả 181 câu khớp baseline cũ, cả ba metric
không đổi. Mức tăng không đến từ chỉ thay scorer.

Adaptive: **114 Hybrid, 67 BookRAG**, 0 clarification cuối, 0 escalation,
0 router fallback. 83 calls clarification vẫn được thực hiện và đều cho
đi tiếp; không mô tả thành bỏ hoàn toàn clarification. BookRAG-only có 181
calls planner. Adaptive có 331 LLM calls retrieval tổng 300.423 tokens, prompt
lớn nhất 1.166 tokens; Hybrid-only không gọi LLM ở retrieval. Tổng tokens này
là tổng toàn run, không phải context một request. Không có generation/verifier
call trong benchmark; 543 records, 0 service errors, 0 retry.

Audit độc lập tính lại toàn bộ scores/UTF-8 bytes, kiểm 168 source/code/config
hashes, stages và baseline text: **0 audit errors / 0 hash mismatches**. Audit
chạy trước khi thêm generation coverage. Snapshot 163 code/config files giữ
code đo; dữ liệu/model vẫn tham chiếu manifest, không sao chép secrets. Bản sửa
generation sau đó chỉ thay `grounded.py` và thêm `document_coverage.py`, không
tham gia `retrieve`. Resume folder cũ sẽ fail hash guard: chạy thử mới phải
chọn output directory mới.

| Chi phí retrieval đo trong run tuần tự | BookRAG-only | Adaptive | Hybrid-only |
| --- | ---: | ---: | ---: |
| Text bytes trung bình | 24.887 | 31.409 | 35.733 |
| Text bytes lớn nhất | 35.984 | 35.997 | 35.997 |
| Median latency | 9,42 s | 11,14 s | 0,20 s |
| p95 latency, nearest rank | 14,75 s | 22,96 s | 0,25 s |

Latency là đo retrieval, theo thứ tự BookRAG → Adaptive → Hybrid trên runtime
warm dùng chung cache, chưa là benchmark load độc lập/cold start. Không kết
luận Adaptive rẻ hoặc nhanh hơn Hybrid: LLM routing/planning có chi phí. Byte
text không gồm metadata; serialized evidence trung bình lần lượt khoảng
43.247 / 47.143 / 49.681 bytes, cũng chưa là toàn bộ prompt generator.

## Các lỗi retrieval còn lại

Adaptive còn 6/181 câu chưa đủ mọi nhóm. Giữ chúng trong denominator và trace:

| Case | Adaptive final recall | Book-only | Hybrid-only | Chẩn đoán |
| --- | ---: | ---: | ---: | --- |
| pilot-008 | 0,375 | 0,375 | 0,375 | Câu nhiều nhóm loại trừ GPA, cả hai retriever chưa đủ |
| pilot-060 | 0 | 1 | 0 | Router chọn Hybrid; Book tìm đủ hình thức đào tạo |
| pilot-072 | 0,333333 | 1 | 0,333333 | Router chọn Hybrid; Book tìm đủ quy định điểm P |
| pilot-139 | 0,5 | 1 | 0,5 | Router chọn Hybrid; Book tìm đủ thành phần chuẩn đầu ra |
| pilot-143 | 0,666667 | 1 | 0,666667 | Router chọn Hybrid; Book tìm đủ điều kiện dự thi |
| pilot-150 | 0,333333 | 0,333333 | 0 | Đã có đúng ARTICLE trong candidates nhưng chưa đủ mọi khoản để credit cả điều |

Book-only cũng có một câu kém hơn Hybrid: pilot-021, final recall 0
so với Hybrid/Adaptive 1. Không thay toàn Adaptive bằng Book-only dù mean
Book cao hơn. Bốn router misses nêu trên cho thấy cần sufficiency kiểm từng
facet và escalation có bằng chứng thiếu, thay vì chỉ kiểm có văn bản hay chưa.
Không hardcode bốn câu hoặc ép mọi câu đa văn bản sang BookRAG.

Phần nghiên cứu tiếp: question-only facet plan → kiểm căn cứ cho từng facet
theo từng document → chỉ escalate nhánh còn thiếu trong budget cố định; test
phải có cả đủ/thiếu/nguồn mâu thuẫn và genuine ambiguity. Đây là hướng chưa
triển khai trong T84; hiện chưa có gate semantic sufficiency cho retrieval.
Sau đó cần bộ held-out được duyệt và matched Standard/Hybrid/Graph + full
answer/citation evaluation để đánh giá mục tiêu đề tài cuối.

## Verification và artifact

**884 tests PASS** sau generation coverage/order fix; Ruff PASS; mypy **145 source files
PASS**. Suite trước generation có 865 tests. Một warning deprecation từ
Starlette TestClient, không có test skipped để giảm tiêu chuẩn. Có regression tests cho
fragment thiếu, heading giả toàn điều, scope, nguyên family nhiều POINT, metadata
lớn, clarify intent, schema/fallback và ba variants. API source response giữ
contract công khai khi internal metadata thêm fragments.

- Trước: `tmp/t84/before-rescored-final/{report.json,rescored-cases.jsonl}`.
- Sau: `tmp/t84/retrieval-improved-v2-20261004/{manifest.json,cases.jsonl,report.json,audit.json,analysis.json,source-snapshot/}`, đủ 543 records.
- Answer/citation smoke trước: `tmp/t84/answer-smoke.jsonl`; thử wire đầu: `tmp/t84/answer-smoke-after.jsonl`; wire sửa: `tmp/t84/answer-smoke-final.jsonl`.
- GPU cleanup: `tmp/t84/retrieval-improved-v2-20261004/gpu-cleanup.json`, đã dừng container đúng app và kiểm list `[]`.
- Verification cuối: `tmp/t84/retrieval-improved-v2-20261004/generation-verification.json` và `tmp/t84/answer-smoke-audit.json`.

Mỗi câu chạy question → clarification/router → nhánh được chọn → selected
context; không ghép hai nhánh theo đáp án. Forced variants dùng đúng retriever
production và bỏ routing theo định nghĩa baseline. Service errors giữ trong
artifact, không loại denominator; retry giữ attempts và khóa input/code hashes.
Kết quả retrieval đã chốt đủ 181/181 từng variant và audit xong.

Answer smoke đầu (production T84 retrieval, chưa có doc-coverage wire): B+, học
cải thiện và rút môn tuần 5 đều ANSWER/verifier PASS, không chọn document trước.
So sánh cảnh báo học vụ 2014/2022: hai khoản đầy đủ có trong selected context,
nhưng generator thiếu citation 2014 qua các repairs; verifier FAIL và ABSTENTION.
Đây là lỗi downstream coverage, không gán cho retrieval. Typed `documentCoverage`
đã áp dụng sau khi benchmark đóng: validate từng requested document phải có
claim dẫn chính document đó, hoặc khai báo nguồn thực sự thiếu. Retry bounded
có feedback document cụ thể; citation validation chạy trước coverage. Giữ public
response, question parts, single-doc wire và verifier. Không tạo claim/citation
để lấp coverage và không coi coverage là entailment.

Kiểm đối chiếu scan canonical: Điều 41 khoản 1/2014 tại PDF page 42 (in trang
40), Điều 44 khoản 1/2022 tại PDF page 47 (in trang 46). Điểm c của bản 2022
thêm điều kiện số tín chỉ không đạt trong học kỳ vượt 50% khối lượng đăng ký,
bên cạnh tín chỉ F tồn đọng quá 24; cả hai giữ đoạn thẩm quyền lựa chọn điều
kiện của đơn vị. Hai nhóm đầy đủ đã có trong context trước sửa generation.
Ảnh kiểm nguồn lưu `tmp/t84/source-{2014-warning-p42,2022-warning-p47}.png`.

Rà soát staging: 58 tests liên quan PASS; mutation trên bản sao riêng bỏ
kiểm tra claim dẫn đúng document gây 1 FAIL/57 PASS, sau đó phục hồi bản sao.
Citation validation chạy trước coverage; coverage không xác nhận entailment
và không thay semantic verifier. Source runtime đã giữ nguyên suốt benchmark.

Smoke wire đầu: ba câu ANSWER/PASS, so sánh 2014/2022 ERROR trước verifier.
Diagnostic riêng bằng public generator lưu `tmp/t84/generation-diagnostic.json`:
cả hai output tạo arrays claimIndices 80 phần tử lặp trong khi số claims thực
ít hơn, local uniqueness validator từ chối đúng. Output đầu đã dẫn đúng cả
point c/2014 và point c/2022, nên không quy lỗi này cho retrieval.

Sửa follow-up: schema sections đứng trước documentCoverage, viết claims trước
rồi ánh xạ indices thực có; maxItems/maxindex theo số question parts. Giữ local
unique/bounds và chuyển lỗi chỉ nằm ở coverage thành feedback safe nêu field,
không sao chép raw model errors vào prompt. Không tự deduplicate/credit lỗi.
Bốn regression tests RED → GREEN cho order/bounds/retry. Không thêm keyword
`uniqueItems`: [vLLM backend XGrammar](https://docs.vllm.ai/en/latest/api/vllm/v1/structured_output/backend_xgrammar/)
kiểm keyword này là unsupported; uniqueness được kiểm ở local validator.
62 tests liên quan, suite cuối 884 tests và Ruff/mypy PASS. Các attempts thất bại
được giữ, không thay bằng kết quả thành công.

## Answer/citation smoke cuối và GPU

Bốn câu dùng cùng wording/context rỗng như smoke trước, không chọn quy chế.
Tất cả **ANSWER/verifier PASS**, mỗi câu một generation call, không generator
retry hoặc workflow repair. Audit checks: 4 records, citation canonical pages
khớp SourceResolver, 0 audit errors. Đây là smoke + automated verifier, chưa là
full answer/legal correctness evaluation trên 181 câu.

| Câu | Trước coverage | Sau coverage/order fix | Total tokens trước → sau | Max prompt sau |
| --- | --- | --- | ---: | ---: |
| B+ tương ứng điểm số | ANSWER/PASS | ANSWER/PASS, đủ 3 văn bản | 30.585 → 30.879 | 17.041 |
| Điểm nào học cải thiện | ANSWER/PASS | ANSWER/PASS, đủ 3 văn bản | 41.859 → 42.175 | 21.793 |
| Rút môn tuần 5, quy chế 2010 | ANSWER/PASS | ANSWER/PASS | 42.358 → 42.358 | 22.526 |
| So sánh cảnh báo F/không đạt 2014–2022 | ABSTENTION/FAIL thiếu 2014 | ANSWER/PASS, dẫn đủ 2014/2022 | 66.466 → 40.930 | 21.572 |

Hai câu đầu tăng nhẹ usage do coverage wire; không tuyên bố mọi câu đều giảm
token. Lần wire đầu B+ có retry, 51.338 tokens; sau sửa order về 30.879 với
4 provider calls. Prompt lớn nhất của bốn câu cuối là **22.526 tokens**,
max total của một request **22.823**, khác với tổng usage cộng nhiều calls.
Các role vẫn dùng requests riêng; bằng chứng lưu trong RAM theo workflow.

Kết quả cụ thể: B+ 8,0–8,4 theo cả ba bản; học cải thiện 2010 D trở lên,
2014/2022 D hoặc D+; so sánh cuối dẫn điểm c khoản 1 Điều 41/2014 và điểm c
khoản 1 Điều 44/2022, nêu phần thêm điều kiện tín chỉ không đạt trong học kỳ
vượt 50% khối lượng đăng ký. Không diễn giải thành mọi hồ sơ tự động bị cảnh
báo; đoạn thẩm quyền áp dụng điều kiện vẫn nằm trong căn cứ đầy đủ. Citation
2022 B+ dùng canonical page start 43 của node trải 43–44; dòng B+ nằm ở PDF
44 (in trang 43), không khẳng định dòng đó nằm ngay page 43.

Đã dừng graceful container `ta-01M43R2A8G778CTS7AJ3AG1QXR` thuộc app
`ap-WkAAZ6yL8ZLyGh4QfFYJbU` và kiểm Modal container list **`[]`** sau shutdown.
Không gọi inference sau cleanup. App vẫn deployed, min 0/max 1/idle 60 s;
lần dùng tiếp khởi GPU lại và có chi phí. Cold start ở smoke B+ được ghi trong
timing routing, không đưa vào bảng latency retrieval warm phía trên.

Preflight đầu giữ ở `tmp/t84/retrieval-improved-20261004/`: 28 records,
INCOMPLETE, không dùng làm kết quả sau. Phát hiện empty source lines làm scorer
false negative; test tái hiện RED rồi sửa bỏ dòng rỗng khi kiểm fragments. Toàn
bộ 93 eval tests, Ruff/mypy PASS sau sửa. Rescore trước cũng chạy lại bằng code
này, cùng protocol 2.2. Đã render/đọc scan 2022 PDF page 21 (in trang 20): toàn
nội dung Điều 22, cả phần mở đầu và bốn khoản, có đúng trong canonical scan.
Không sửa nguồn/labels để xử lý false negative của scorer. Run retrieval và
smoke chạy nối tiếp do Qdrant local có exclusive process lock.
