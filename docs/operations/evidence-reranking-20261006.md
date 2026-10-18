# T98 — Rerank căn cứ BookRAG và Adaptive

Thử nghiệm tiếp theo với AITeamVN/Vietnamese_Reranker đã hoàn tất tại
[T99 — kết quả và nguyên nhân](vietnamese-reranker-20261007.md). Saved @5 giảm;
cả T98 và classifier tiếp tục DISABLED. Kết quả dưới đây vẫn là riêng T98.

06–07/10/2026. COMPLETE / NEGATIVE_FRESH_CONFIRMATION. Không sửa corpus/index/gold/scorer; runtime mặc định
DISABLED. [Plan](../../tasks/evidence-reranking-plan.md),
[ADR-0056](../decisions/0056-question-grounded-evidence-reranking.md).

## Thay đổi đã kiểm offline

- `retrieval/evidence_reranking.py`: Qwen nhận question + selected text, chọn tối
  đa 10 units liên quan với quote nguyên văn và các ý hỏi. Không gold/caseId.
- RELEVANCE ưu tiên relevance; FACET_COVERAGE ưu tiên thêm ý hỏi chưa phủ.
  Giữ nguyên mọi atomic unit/text/source metadata/score, phần còn lại xếp phía sau.
- BookRAG opt-in sau selection; Hybrid và router giữ nguyên. Provider/schema/ID/
  quote lỗi giữ thứ tự cũ, ghi FALLBACK. Quote tồn tại không chứng minh relevance.
- Saved ablation API/CLI/wrapper có source/code freeze, canonical score rebuild,
  exact input dedupe, durable START/FINISH. GPU stop/verify trong finally.

992 tests offline PASS (74,37s), lint PASS, strict mypy 150 files PASS, PowerShell syntax
PASS. Tests bao gồm nguyên text/atomic proof, diversity, ID/quote/facet lỗi,
provider timeout, prompt isolation, default-disabled/opt-in, canonical tamper,
resume input change, source/output overlap và exact input dedupe.

## Protocol A

Nguồn nguyên `tmp/t97/input-201-300.json` và `tmp/t97/retrieval-201-300-20261006`.
261 latest grounded records được rebuild/kiểm score trước network. 159 records
Hierarchy có 87 exact inputs; cùng input dùng cùng Qwen decision. Ba phương pháp
đều có ORIGINAL/RELEVANCE/FACET_COVERAGE; Hybrid không rerank. Budget text 36.000
UTF-8 bytes và scorer 2.2 giữ nguyên. A là rerank saved context, không chạy lại
router/retrieval, không generation/verifier/answer judge. 13 non-grounded N/A.

Output A hoàn chỉnh: `tmp/t98/saved-rerank-v3/manifest.json`, `provider-receipts.jsonl`,
`cases.jsonl`, `comparison.csv`, `report.json`, `gpu-cleanup.json`.
Hai code hashes khóa trước live; không thay prompt/policy sau xem score.

## A — Kết quả đổi thứ tự trên context T97 đã lưu

Macro trung bình trên 87 câu có căn cứ; 13 câu còn lại không có Recall. @5 là
5 evidence units đầu, không phải 5 điều hoặc 5 tokens. Scorer kiểm source excerpt
thực sự xuất hiện trong text. Không đổi độ lớn units giữa các mode của một method.

| Method / mode | Recall@5 | MRR@5 | Recall toàn context |
|---|---:|---:|---:|
| Hybrid — giữ nguyên | 95,40% | 89,21% | 98,85% |
| Book — ORIGINAL | 89,27% | 84,18% | 100,00% |
| Book — RELEVANCE | 90,80% | 90,02% | 100,00% |
| Book — FACET_COVERAGE | 90,80% | 88,52% | 100,00% |
| Adaptive — ORIGINAL | 89,85% | 85,61% | 100,00% |
| Adaptive — RELEVANCE | 90,80% | 90,36% | 100,00% |
| Adaptive — FACET_COVERAGE | 90,80% | 88,87% | 100,00% |

Cả hai mode có cùng thay đổi @5: Book 6 thắng / 2 thua / 79 hòa (+1,53 điểm
phần trăm); Adaptive 5 thắng / 2 thua / 80 hòa (+0,96 điểm phần trăm). Các câu
giảm là pilot-210 và pilot-250, từ 1 xuống 0; vẫn giữ full-context recall=1.
Không loại hai câu này hoặc sửa policy theo labels. Pilot-294 tăng từ 0 lên 1/3,
vẫn chưa đưa đủ cả ba nhóm căn cứ lên top 5. RELEVANCE tốt hơn về MRR trong A.

| Segment | Grounded | Book @5 cũ → mới | Adaptive @5 cũ → mới | Hybrid @5 |
|---|---:|---:|---:|---:|
| 201–250 (v8) | 37 | 79,73% → 81,08% | 79,73% → 81,08% | 94,59% |
| 251–300 (v9) | 50 | 96,33% → 98,00% | 97,33% → 98,00% | 96,00% |

87 calls vật lý, 968.072 tokens có đầy đủ usage; 76 APPLIED, 11 FALLBACK.
561 proof annotations: 417 hợp lệ, 144 bị loại; 166 annotations lặp được gộp.
Book 76 applied/11 fallback; Adaptive 66 applied/6 fallback/15 Hybrid skipped.
Fallback vẫn nằm trong mẫu số. Có 783 records và 0 context preservation failures.
Audit replay offline toàn bộ 87 raw outputs, không network, kiểm nguyên units/
text/metadata; 24 file index/config/gold được khóa vẫn đúng hash.
`offline-audit.json` và `gpu-cleanup.json` lưu xác nhận; containersAfter=[].

Gate đã ghi trong plan **trước score v3** ưu tiên FACET_COVERAGE nếu @5 tăng ở
cả Book/Adaptive và full recall không giảm. Mode này đạt gate, nên B dùng
FACET_COVERAGE; không chọn lại RELEVANCE sau khi xem MRR. Lợi ích A nhỏ và chưa
vượt Hybrid về @5; đây không phải kết quả retrieval chạy mới.

## B — Đo mới qua runtime và router

Đã chạy mới đúng 100 câu 201–300, Book/Adaptive/Hybrid, mode FACET_COVERAGE;
87 grounded được chấm, 13 non-grounded vẫn chạy và ghi states nhưng Recall N/A.
Adaptive nhận question rồi đi qua clarification/router/nhánh retrieval như
runtime; không lấy routes của A. Output riêng:
`tmp/t98/retrieval-router-v3-20261007/`. Wrapper ngoài dùng finally dừng và kiểm GPU.
Không gọi final-answer generator hoặc answer judge. 300 latest records = 300
attempts, cả ba methods COMPLETE, mỗi method n=87 scored; 39 records N/A.

| Method | T97 @5 | B mới @5 | Chênh lệch | B MRR@5 | B recall toàn context |
|---|---:|---:|---:|---:|---:|
| Book + FACET_COVERAGE | 89,27% | 86,21% | −3,07 đpt | 90,36% | 100,00% |
| Adaptive + FACET_COVERAGE ở Book | 89,85% | 87,36% | −2,49 đpt | 90,94% | 100,00% |
| Hybrid — giữ nguyên | 95,40% | 95,40% | 0,00 đpt | 89,21% | 98,85% |

| Segment | Grounded | Book B @5 | Adaptive B @5 | Hybrid B @5 |
|---|---:|---:|---:|---:|
| 201–250 | 37 | 75,68% | 75,68% | 94,59% |
| 251–300 | 50 | 94,00% | 96,00% | 96,00% |

**Không tái hiện được cải thiện của A. Không promote reranker.** MRR tăng nghĩa
là thường tìm được một căn cứ liên quan sớm hơn, nhưng không đảm bảo đủ các nhóm
căn cứ trong top 5. Full context vẫn đủ ở Book/Adaptive do chỉ đổi thứ tự.

### Audit và nguyên nhân giảm

`offline-audit.json`: 174 input/code hashes và 24 protected hashes PASS; rebuild
canonical context/score của toàn bộ 261 grounded records PASS, permutation
check toàn bộ 300 records PASS. Không có network trong audit. Scorer và gold
không đổi. Tập node/text bằng chứng và final routes trùng T97 ở cả 87/87 câu của
từng method; Adaptive grounded vẫn 72 Book / 15 Hybrid. Trên toàn bộ 100 câu,
router chọn 81 Book / 19 Hybrid; không có escalation.

Khôi phục thứ tự trước rerank từ `inputEvidenceIds` trên **chính context mới B**
cho @5 đúng bằng T97: Book 89,27%, Adaptive 89,85%. Sau rerank: Book 5 thắng /
6 thua / 76 hòa, Adaptive 4 thắng / 5 thua / 78 hòa. Vì vậy mức giảm ở đây đến
từ xếp lại bằng chứng, không phải router chọn sai thêm nhánh, retrieval mất
units, byte budget, thay scorer hoặc thay gold.

159/159 Hierarchy inputs có hash messages (question + ordered evidence) trùng
inputs A. Provider settings dùng cùng Qwen, non-thinking, max output 2048,
temperature=0. Các decisions khác giữa hai lượt: không được coi temperature=0
là đảm bảo output lặp lại từng bit; nguyên nhân backend cụ thể chưa được xác
định. Điều được xác nhận là lựa chọn semantic của Qwen chưa ổn định/đáng tin
cậy trên context dài và nhiễu, dù schema/quote hợp lệ.

- pilot-210: thêm ý về cách cải thiện và quy trình không được hỏi; ưu tiên cả
  căn cứ 2014 và các điều học lại, đẩy bộ điều kiện 2022 cần đủ ra ngoài top 5.
- pilot-281: câu hỏi về thời hạn công bố điểm; facets mở sang vắng thi, thi phụ,
  cảnh báo và thôi học. Không ưu tiên khoản về công bố điểm đang có trong context.
- pilot-293: hỏi tín chỉ xét năm đào tạo; chọn các khoản về đăng ký học phần và
  khối lượng tích lũy, bỏ khoản trực tiếp quy định xếp năm đào tạo khỏi ưu tiên.

Đây là ví dụ chẩn đoán, không thêm rules cho các case trên. Quote đúng nguyên
văn chỉ chứng minh đoạn đó tồn tại, chưa chứng minh nó trả lời ý hỏi. APPLIED
chỉ nghĩa decision hợp lệ về contract, không nghĩa cải thiện điểm/đúng pháp lý.

Chẩn đoán offline hậu kiểm dùng RELEVANCE trên **cùng decisions B**, không gọi
LLM: @5 vẫn Book 86,21%, Adaptive 87,36% (`posthoc-relevance-diagnostic.json`).
Vì vậy đổi riêng greedy FACET_COVERAGE sang relevance cũng không cứu được @5
của lượt này; vấn đề chính là chọn/annotate units của LLM. Chẩn đoán hậu kiểm
không được dùng để chọn lại mode hoặc promote theo best-of.

pilot-294: Book/Adaptive full=1, @5=1/3; Hybrid full=0, @5=0 như T97. Tìm đủ
căn cứ cuối vẫn khác việc đưa đủ các nhóm lên top 5. Không kết luận chất lượng
câu trả lời từ hai chỉ số này.

### Chi phí và shutdown B

| Method, đủ 100 câu | LLM calls | Tokens đã ghi | Prompt lớn nhất/request | Mean text bytes, 87 grounded |
|---|---:|---:|---:|---:|
| Book | 200 | 1.160.083 | 12.698 | 34.426,34 |
| Adaptive | 334 | 1.515.934 | 16.163 | 34.827,85 |
| Hybrid | 0 | 0 | 0 | 35.691,39 |

B tổng 534 calls/2.676.017 tokens; tokenUsageComplete=true cho records hoàn
thành. Trong đó rerank riêng 181 calls/2.024.895 tokens, median 30,83 giây/call.
334 calls Adaptive gồm routing 100, planning 81, reranking 81, clarification 43,
clarification_grounding 29; đây không phải final-answer evaluation.
Tokens cộng dồn qua nhiều requests không phải context của một request.

Rerank B: 172 APPLIED/9 FALLBACK, tất cả fallback là INVALID_RERANK_OUTPUT,
không retry theo điểm. 1.277 annotations: 970 hợp lệ, 307 bị loại, 353 lặp gộp.
Riêng 87 grounded: Book 83 applied/4 fallback; Adaptive 69 applied/3 fallback/
15 Hybrid skipped. Runtime B lưu normalized decision/proof audit; raw-response
replay đầy đủ được thực hiện ở A, không tuyên bố B có raw-response receipts.

Wrapper exitCode=0; dừng 1 container, containersAfter=[] lúc 10:53:28 ngày
07/10/2026 (Asia/Saigon), trước audit offline. Các requests kết thúc; không còn
GPU phục vụ lượt benchmark này. Tổng tokens có receipt của v1/v2/A/B là
3.712.181; không bao gồm usage chưa biết của hai lượt bị ngắt.

Lượt B đầu bị ngắt trước có record; kiểm tra không còn process evaluation,
`gpu-cleanup-interrupted.json` xác nhận inventory=0. Tiếp tục cùng manifest/code
bằng thin operational wrapper `tmp/t98/run-fresh-b.ps1`, không đổi policy hoặc
dùng response đã lưu ở A. Usage của request đang chờ khi ngắt không có receipt;
tổng usage các records hoàn thành không được coi là tổng billing tuyệt đối.

## Tái hiện và kiểm chứng

A gọi API công khai `edu-law-eval evidence-rerank-saved` qua wrapper
`apps/modal_qwen/rerank-evidence.ps1 -OutputDir tmp/t98/saved-rerank-v3`.
Checkpoint đã hoàn tất thì replay receipts, không gọi lại theo score. Code/input
hash khác bị từ chối resume, cần output directory mới.

B dùng `evaluate-retrieval.ps1 -Candidates tmp/t97/input-201-300.json
-RerankMode FACET_COVERAGE -IncludeHybrid -IncludeNonGrounded`, output riêng,
và gọi `stop-containers.ps1` trong finally. CLI chỉ nối API package; wrapper
chỉ cấu hình/auth/process cleanup, không chứa logic ranking hoặc scoring.

Verification offline đã chạy:

```powershell
uv run --locked --offline pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/t98/pytest-complete -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api apps/modal_qwen
```

Strict mypy 150 source files Python 3.12 PASS và hai PowerShell wrappers parse
PASS. Unit tests không gọi mạng. Live audit là dữ liệu của lượt đo riêng, không
được coi là unit-test mock hoặc đánh giá pháp lý của con người.

## Ranh giới diễn giải

Chỉ kết luận tác dụng ranking trên development đã xem. Không tuyên bố held-out
generalization, human-reviewed gold, precision đầy đủ hoặc answer accuracy.
Nếu A có lợi không giảm coverage mới chạy B qua router thật; mặc định vẫn
disabled cho đến có kiểm chứng đủ. A đã đạt gate, B cho kết quả âm: tiếp tục
DISABLED. Không ghép toàn điều để làm đẹp Recall@5.
ACD và QLoRA không nằm trong thay đổi.

Implementation và phép đo hoàn tất; **hypothesis cải thiện ổn định chưa được
chứng minh**. Không thêm regex/case IDs/legal thresholds trong reranker. Tuy
nhiên bộ này đã dùng phát triển, nên không tuyên bố không overfit/generalize.
Hướng tiếp theo cần kiểm lựa chọn semantic trên tập chưa dùng phát triển và
đánh giá trả lời đầy đủ; không tiếp tục chỉnh theo các case giảm của B.

## Chẩn đoán contract trước score A

v1 bị dừng: 5 FINISH FALLBACK và một START interrupted, 56.551 tokens đã ghi;
usage của call interrupted không có, không coi là tổng billing. GPU after=[].
v2 diagnostic chỉ một input (11.541 tokens), FALLBACK vì ID lặp; raw response
cũng có hai quotes bỏ newline nên không exact. GPU after=[]. Giữ artifacts riêng,
không loại record lỗi hoặc chấm best-of.

Parser v3 kiểm từng proof: bad ID/quote/facet loại khỏi ưu tiên, valid annotations
cùng unit union facets/max relevance, không nhân đôi unit hoặc cộng điểm lặp.
Schema/provider hoặc hết valid proof fallback toàn response. Quote exact không
được nới; raw/rejection/merge receipts giữ. Replay offline diagnostic v2 có 9 raw,
7 valid, 2 rejected, 2 merged và nguyên 42 units. Fix dựa trên lỗi output contract,
không gold/score. Role rerank Qwen riêng max output 2048, các role cũ giữ budgets.
992 full offline tests/lint/mypy PASS sau fix; B có opt-in non-grounded để ghi đủ
100×3 states, 13 non-grounded Recall N/A. Gate mode được chốt trước score v3.
