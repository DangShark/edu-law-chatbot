# T121A — Branch-contribution protocol v1

14/10/2026. **APPROVED_SCOPE_AND_BUDGETS; OFFLINE_VERIFICATION_IN_PROGRESS.**
[ADR0087](../decisions/0087-branch-contribution-live-protocol.md). Không suy ra
technical readiness từ approval; chỉ freeze/run sau D4/A2 đạt. Ghi thay đổi
trước live, không thay recipe khi đã thấy output. Không dùng freeze T117 để chạy
runtime mới; mọi results/attempts cũ bất biến.

## Câu hỏi nghiên cứu và conditions

1. H và T bổ sung nhau đến đâu trên cùng pipeline sinh/kiểm câu trả lời?
2. Router thực tế khai thác hay bỏ lỡ các cơ hội đó?
3. Native Hybrid và internal Hybrid khác ở retrieval unit/selection đến đâu?
4. Bao nhiêu thất bại là shared downstream thay vì branch selection?

| ID | Intervention | Không được diễn giải thành |
|---|---|---|
| N_NATIVE_HYBRID | Native B2 dense+BM25+RRF qua canonical bridge/common workflow | Internal Hybrid hoặc legacy baseline generator |
| H_INTERNAL_HYBRID | Force HYBRID_RAG nội bộ; không escalation | Baseline N hoặc production router |
| T_HIERARCHY | Force HIERARCHICAL_RAG/BookRAG; không fallback | Baseline B3 Graph |
| A_ADAPTIVE | Router/escalation production thật | Post-hoc oracle chọn nhánh bằng gold |

Mỗi condition chạy fresh shared clarification/router analysis, cùng DEEP
non-thinking role; forced conditions chỉ override retrieval choice sau analysis,
không bypass missing facts hoặc generation/verifier. Ghi forced intervention,
initial/final route và lỗi. Đây không phải fixed-analysis retrieval-only ablation;
analysis có thể biến động, cần báo như giới hạn. N giữ native chunk text/IDs,
H/T giữ article/family units; ranking units không có cùng kích thước ngữ nghĩa.

## Profile và context

- Cùng Qwen3.5-4B EmpirioLabs alias qwen3-5-4b, temperature0, thinkingOFF,
  webSearchOFF, timeout240s, transport retries0; provider revision UNKNOWN.
- Role output budgets decision/planner1024, fast8192, deep16384, rerank2048,
  support4096. Rerank/support/research reviewer flags vẫn OFF, không gọi hai role đó.
- Cùng pinned AITeamVN embedding/2.048, corpus3docs, canonical Tree và indexes.
  Không rebuild/migrate/relabel hoặc chỉnh scorer/prompt theo output.
- Selected evidence text≤36.000UTF8bytes sau common heading presentation, whole
  units, không cắt từng câu để lấp budget. Đây là **selected information-text
  budget**, không phải toàn wire prompt hay bằng nhau về số unit/token. Canonical
  citableSources chỉ lặp fragments đã hiện (D2), không thêm hidden body. Phải lưu
  actual generation payload/input hashes và wire usage: text/metadata/citable
  duplication/JSON overhead vẫn làm token count khác giữa methods. Không claim
  same token cost hoặc cùng wire-byte cap. Router reason không đổi DEEP role.
- Source/ID/error boundary T113D được dùng chung N/H/T/A. Tối đa2schema attempts,
  answer repairs≤2; source ownership violations giữ existing fail-fast policy.

## Sample, order và quyền mới

Development source là exact frozen50 tại
`tmp/t117/protocol-v6-20261013/sample/sample.json`, SHA256
`3dc93dd7079490397c220c248deef137b78265c7ad3159d9094501523526d7fb`.
45grounded/5behavior; gold300 user-approved, không tái author hoặc duyệt lại.
Copy sample vào new protocol folder và kiểm với dataset hash trước freeze.
Không sửa sample T117, không gọi reused50 là independent/held-out.

- Case order shuffle từ sorted IDs, seed20261014; method order shuffle riêng
  trong từng case theo cùng seeded RNG; lưu toàn bộ pair order trước inference.
- Smoke chọn bằng metadata: sorted IDs của DIRECT và SCENARIO_CALCULATION,
  `Random(20261014).choice` một ID mỗi nhóm;2cases×4methods=8slots. Không dùng
  saved scores để chọn. Freeze smoke IDs/order trước model call.
- SMOKE≤256Qwen physical calls; DEVELOPMENT≤6400;≤32/workflow;8h/batch. Counter
  write-ahead trước transport, mọi correction/error tính calls. Không reuse cap
  dư, resume, retry cả case hoặc mở thêm sweep khi gate không đạt.
- Judge≤720physical attempts,≤2/unique saved input,8h. No Qwen calls khi chấm.
  Query và judge reservations tách riêng, duy nhất theo freeze; thư mục output
  mới không tạo quyền rerun một reservation đã dùng.

## Gates, failures và artifact lineage

Preflight trước credentials: D4 receipt, offline tests, protected/source/index/
baseline hashes, sample/pairs/profile/roles, freeze file set (kể cả untracked
runtime modules), input paths dưới workspace và model/index manifests đầy đủ.
Không hash/đọc `.env`, checkpoint cache hoặc generated Next types vào source
freeze; không tải model mới. Credentials chỉ provider/CLI tự đọc private env
khi live được chốt; không in key hoặc đưa vào subprocess/frontend/archive.

Smoke gate yêu cầu đủ8settled slots, cùng shared pipeline/profile, methods đúng
intervention, sources/budget/attempt lineage không drift và ≥1grounded draft mỗi
method. Semantic/handled output error vẫn là outcome, không yêu cầu method thắng.
Nếu không đạt: giữ FAIL/INCOMPLETE, không tự mở development hoặc đổi smoke cases.

Fatal stop: source/file-set/profile/model drift; config/auth HTTP400/401/403/404;
unexpected exception; disabled role; cap/deadline;3transport failures liên tiếp;
không có trace/attempt pairing hoặc source identity không thể audit. Provider
output/schema/source-verdict failures đã được workflow xử lý thành ERROR/FAIL
không tự là hạ tầng fatal. Giữ nguyên raw attempts, mọi output, error và NOT_RUN.

Lưu run manifest, reservation, START/FINISH calls, cases, selected/presented/final
context, PRE draft/context, POST response, clarification/verifier/repair, initial/
final route, token/time/model wire fields và safe output rejection diagnostics.
No headers/credential/upstream error body. Sau run source/hash/counter audit.
No hidden whole-case retry/best-of; input drift chỉ được xử lý bằng disposition
mới có approval, không vá frozen run rồi tiếp tục.

Generation và judge artifacts được seal theo exact file-set/freeze hash; sau judge
phải kiểm source/reservation/360stage identities/counter và replay parser/citation
gate từ raw responses offline, không gọi model lại. PRE failure vẫn làm phép đo
INCOMPLETE dù POST đủ điểm. Unsealed partial outputs chỉ giữ hồ sơ, không được
đọc như settled scores. Router diagnostics thiếu A score giữ unknown/null, không
gọi đó là không bỏ lỡ; behavior agreement chỉ là type, không semantic correctness.

## Metrics, judge và thống kê khóa trước output

- Primary: Recall@5 trên45grounded, và Strict POST= Citation∧Reasoning∧Conclusion.
  Workflow ERROR/non-answer không bị loại khỏi grounded denominator. PRE chỉ
  secondary; không chọn PRE nếu POST thấp hơn để báo điểm chính.
- Secondary: MRR@5/final-context coverage, PRE/POST losses, behavior5, workflow
  failure, tokens/time/calls. Không so point estimates như superiority proof.
- Judge official DeepSeek deepseek-flash, temp0/thinkingdisabled/output2048,
  existing LEGACY rubric, provisional. Judge saved inputs blind method labels,
  dedupe exact generated prompt; giữ slot mapping. Missing draft/error xử lý theo
  existing saved-input scoring, không tự tạo câu trả lời để judge. Judge failures
  giữ INCOMPLETE/unknown, không lọc khỏi cặp hoặc selective rejudge.
- Predeclared contrasts: A−N,A−H,A−T cho hai primary metrics=6contrasts. Dùng
  paired family-cluster bootstrap10.000,seed20261010 như module hiện có,CI95%
  và99,1667% (Bonferroni family6). Không đổi seed/test/contrast sau khi thấy điểm.
- Báo breakdown theo caseType/version đã có metadata; không mining subgroup
  thuận lợi thành claim chính. Tính H/T cùng đúng/chỉH/chỉT/cùngsai, A chọn/bỏlỡ,
  native-vs-internal khác biệt và shared losses. Post-hoc best-of chỉ là
  diagnostic ceiling, không policy thật hoặc target chắc chắn đạt được.
- Rà source/targeted disagreements quan trọng và random PASS bằng quyền AI review
  đã giao, gắn nhãn AI audit không là human legal certification; không sửa gold300
  hoặc relabel theo model score. T109/T116quality vẫnOPEN.

## T121A4 disposition

Report phải có đủ mẫu số/unknowns, hashes, paired results và limits. Nếu không
đủ data/technical gate: báo INCOMPLETE và blocker, không hứa thắng. Chỉ đề xuất
tối đa một hypothesis tiếp dựa trên bằng chứng: router khi H/T bổ sung nhưng A
bỏlỡ; packing khi candidates đủ nhưng chọn kém; retrieval khi thiếu candidate;
shared downstream khi cả hai nhánh cùng có nguồn nhưng trả sai. Không auto promote.

Development diagnostic không thay final Dense/Hybrid/Graph/Adaptive T122–T124,
không đóng judge calibration hoặc final quality bằng kỹ thuật PASS.
