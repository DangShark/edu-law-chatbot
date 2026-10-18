# T129 — Embedding và tác động graph đã rà nguồn

15/10/2026. **COMPLETE_DIAGNOSTIC / NO_QUALITY_GAIN_DEMONSTRATED.**
User duyệt12 câu×5conditions, tối đa1920Qwen physical calls và240officialDeepSeek
judge attempts. Giữ model/prompt/router/gates/scorer/corpus/gold, không thêm
intervention trong khi đo. [Protocol](../evaluation/t129-graph-impact-pilot-v1.md).

**Kết luận hiện hành:** T128 đang dùng và embedding khớp, nhưng không tăng điểm
retrieval/judge trong pilot. Adaptive cũ/mới cùng Strict POST5/12, bằng native
Hybrid5/12; Recall@5 sau gates45,83% của Adaptive thấp hơn62,50% của baseline.
Giữ graph sạch theo nguồn, không quay lại cạnh sai để tối ưu điểm; không promote
chất lượng hệ thống hoặc prototype từ số liệu này. Kế hoạch tiếp:
[T130–T132](../../tasks/graph-impact-next-step-plan.md), chưa có quyền live mới.

## 1. Dữ liệu thực sự dùng và embedding

Default `configs/retrieval/bookrag-v1.yaml` trỏ
`data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/` (T128).
Default loader xác nhận1513Tree/1475provisions/3661active nodes/2540semantic edges.
Tree/citation/mapping/crosswalk giữ nguyên byte từ parent, tương thích clean Tree
v1.1; không có một Tree text mới bị thay mà chưa embedding. Chỉ graph/labels/scope
và các vector label tương ứng thay. Không đổi corpus/gold hoặc xóa bundle cũ.

Giữ `AITeamVN/Vietnamese_Embedding`, revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, dimension1024/maxLength2048,
L2-normalized/no prefixes. Local model/tokenizer hashes được validator kiểm.
T129 tính lại28label inputs để đối chiếu, minimum cosine với vectors T128 là
**0,99998143198** (>0,9999 tolerance). Exact vector diff với parent đúng28rows;
726family vectors và các entity rows khác nguyên. Sai số rất nhỏ có thể do CPU/
floating-point khác overlay build; không phải nhãn mới dùng vector cũ.

**Không cần full re-embedding.**28hàng đã được cập nhật ở T128 và được kiểm lại
ở T129; Tree/family/Hybrid content không đổi nên không rebuild các index này.
Native baseline inventory cũng kiểm pinned AITeamVN contract, không dùng MiniLM.

## 2. Replay retrieval offline — có kết quả, không phải end-to-end

Replay45grounded cases của development50 T121A với saved planner outputs thật,
question-bound, giữ document scope và memoized query vectors giống nhau cho cả
ba graph releases; không đưa gold/reference vào planner/retrieval. Same36KB budget,
existing scorer.0missingplans/0provider calls. Đây là local exploratory diagnostic,
không phải phép đo live đã khóa hoặc dữ liệu held-out. Code sau đó chỉ được sửa
typing/serialization/formatting trước freeze pilot; không dùng replay làm quality gate.

| Graph | Recall@5 | MRR@5 | Context recall |
|---|---:|---:|---:|
| Original BookRAG bundle |87,78%|77,04%|100%|
| T127 source-reviewed parent |87,78%|77,04%|100%|
| T128 full-reviewed |86,67%|77,04%|100%|

Recall giảm0,5 ở pilot-073 (−1,11điểm phần trăm trên45); MRR pilot-209 tăng0,5
và pilot-279 giảm0,5, triệt tiêu ở mean. Cả45cases có thay đổi text/ID/order của
context, không chỉ thay float score. Không diễn giải context recall100% thành
đủ mọi tiền đề pháp lý hoặc answer accuracy100%. Precision chưa đủ annotation
để chấm; giữ trạng thái INCOMPLETE, không báo một precision giả.

Một giới hạn cơ chế hiện hành: serving loader giữ type/name/document và edges,
không đưa `scope_kind` metadata trực tiếp vào ranker. Các sửa scope vẫn sửa dữ
liệu/audit, nhưng không tự tạo feature ranking mới. Không gọi đây là mất nhánh
Hierarchy hoặc âm thầm thêm scope-aware algorithm trong lúc đo.

Receipts: `tmp/t129/replay-20261015/{report,cases}.json`. Chưa có bằng chứng
retrieval tăng từ sửa graph; vì vậy tiếp tục phép đo trả lời đã duyệt, không
đổi sample/metric để tìm điểm thuận lợi.

## 3. Pilot live đã chạy và khóa kết quả

Freeze `tmp/t129/protocol-20261015/freeze.json`, SHA256
`4e90e97fedb522d299a5a83ca44725187eb81ea621b308728f5fc98ef0213e75`.
Snapshot308authoredfiles tại cùng thư mục, `prelive-receipt.json` pin source ZIP,
sample và verification. Không in/đọc credential để phân tích; chỉ clients nạp
private env, không ghi headers/key trong journals.

12cases chọn theo metadata trước new output: DIRECT044/114/128/215;
SYNTHESIS012/067/146/158; SCENARIO094/251/256/267. Seed20261015,
OLD→NEW resource blocks, thứ tự trong block đã khóa. Reused development,
4/4/4 không đại diện tỷ lệ triển khai và không là held-out superiority test.

- N_HYBRID: native Hybrid dense+BM25+RRF qua common workflow, giữ native chunks.
- T_OLD/A_OLD: forced Hierarchy/actual Adaptive router trên original bundle.
- T_NEW/A_NEW: tương ứng trên T128. Không thay Adaptive bằng forced Hierarchy.

Qwen3.5-4B/EmpirioLabs, temperature0/thinkingOFF/websearchOFF; common pipeline v3,
DEEP16384tokens; experimental profiles/rerank/supportOFF. Optional typed bundle
override chỉ ở trusted factory, không đổi config web qua lại hoặc mutate private
retriever. Preflight local resources cả hai releases trước reservation; old/new
run serial để tránh Qdrant locks/duplicate encoder memory. Remote revision unknown
và temporal blocks/provider nondeterminism là giới hạn phải giữ trong kết luận.

Generation60slots≤1920calls/32perworkflow/8h; fresh exclusive reservation, no
resume/retry whole case/reset/cap transfer. Raw/final context, PRE/POST, errors,
role payloads và usage đều lưu. Valid handled outputerrors là outcomes; drift/
auth/config/model/streak3/cap dừng theo protocol. Source/code/config hiện khóa.

Đã chấm120saved stages độc lập sau generation settled, blinded method label,
official DeepSeek `deepseek-flash`, temperature0/thinkingdisabled/2048tokens,
max2attempts/input và240calls total. Existing LEGACY judge vẫn provisional.
Không chọn PRE thay POST làm kết quả chính, không loại lỗi/nonanswer khỏi mẫu số.

**60/60workflows,412/1920Qwen calls;120/120judge stages,27/240DeepSeek calls.**
Judge có40unique semantic inputs, các NO_ANSWER không gọi model và exact-prompt
dedupe có lineage. Không whole-case retry/selective rejudge.0fatal stop,
0wire transport errors,0technical lineage issues;14responseERROR vẫn là failures
trong mẫu số, không gọi0lỗi chatbot. Cả412Qwen calls có reasoning_tokens0.

### Điểm primary sau các gate

| Condition | Recall@5 | MRR@5 | Context recall | Strict PRE | Strict POST | ERROR/12 |
|---|---:|---:|---:|---:|---:|---:|
| N native Hybrid |62,50%|66,67%|66,67%|8/12|5/12|2|
| T Hierarchy original |45,83%|40,28%|66,67%|6/12|4/12|3|
| A Adaptive original |45,83%|45,83%|66,67%|6/12|5/12|3|
| T Hierarchy T128 |45,83%|40,28%|66,67%|6/12|4/12|3|
| A Adaptive T128 |45,83%|45,83%|66,67%|6/12|5/12|3|

Primary retrieval dùng context cuối sau flow/gates như protocol; không gọi đây
là pure retriever score. Raw context trước gates: N Recall95,83%/MRR100%; T old/new
70,83%/69,44%; A old/new70,83%/79,17%; cả năm conditions context recall100%.
Đơn vị native chunk/family không cùng kích thước; giữ adaptation36KB đã công bố,
không đổi scorer hoặc quy đổi lại unit để nâng điểm.12cases không chứa073 là
ca giảm Recall trong replay45 nên hai phép đo không mâu thuẫn.

Paired12/12families, bootstrap10000/seed20261010, CI95% và adjusted99,1667% cho
3primary contrasts×2metrics. A_NEW−A_OLD và T_NEW−T_OLD đều delta0 ở Recall/Strict,
CI[0;0] chỉ phản ánh các observed pairs bằng nhau, không chứng minh equivalence
toàn miền. A_NEW−N: Strict delta0, adjustedCI[−33,33;33,33]điểm phần trăm;
Recall delta−16,67pp, adjustedCI[−45,83;0]. Không superiority claim từ pilot này.
Các contrasts phụ do generic report xuất thêm chỉ là exploratory, không thêm
primary tests hoặc dùng cùng adjustment để khẳng định phát hiện mới.

Strict POST theo DIRECT/SYNTHESIS/SCENARIO (mỗi nhóm4): N2/3/0; T_OLD2/2/0;
A_OLD3/2/0; T_NEW2/2/0; A_NEW3/2/0. Không chọn subgroup thuận lợi làm kết luận chính.
N-onlycorrect146, A_NEW-onlycorrect114; không có Hierarchy-new-onlycorrect soN
trong12cases. Không suy ra Hierarchy vô dụng toàn miền hoặc router tối ưu.

### Lỗi và kiểm nguồn sau judge

-14ERROR/60 đều ở `clarification_grounding`. Theo case:251 bốn T/A conditions,
  256 cả năm conditions,267 cả năm
  conditions. Guards bắt output không khớp source/schema; đây không tự chứng minh
  validator sai và không được chữa bằng nhận output bị từ chối.
-6CLARIFICATION:215 ở cả năm conditions yêu cầu ngành cụ thể (Luật/Kinh tế...)
  dù hỏi nguyên tắc bảo lưu80%/D theo Điều25(2);251/N hỏi user mức tối thiểu tín
  chỉ trong khi đó chính là quy tắc cần tra cứu. Phân biệt rule query với việc
  quyết định công nhận một học phần cụ thể, không mặc định cứ có “em” là thiếufact.
-9judge-rated PRE1→POST0. Đã kiểm các draft114(3conditions) và094(5conditions)
  đúng ý hỏi/căn cứ nhưng bị completeness đòi thêm nguồn không cần. **Không gọi
  cả9là mất đáp án đúng:**012/N_PRE tự nó thiếu required exception2022 và có
  citation không hỗ trợ mốc QH2014, nhưng judge vẫn cho1.
-146/T_NEW và A_NEW chuyển từ không trả lời ở old sang ANSWER nhưng sai giới
  hạn chương trình thứnhất→thứhai; judge lần này cho0, nhất quán pre-judge audit.
  Số ANSWER củaA tăng5→6 không tạo thêm correct answer; Strict vẫn5.

Primary đã đọc25POST answers/10unique rendered texts và các PRE đối chứng;
targeted check với nguồn/requiredClaims còn phát hiện judge bỏ sót omission:
067cả năm POST thiếu ý chuẩn quốc tế2014 trong requiredClaim2;158/N_POST thiếu
Hiệu trưởng trường thành viên2022 trong requiredClaim3;012/N_PRE thiếu ngoại lệ
Điều51. Đây là post-hoc AI review, không calibration ngẫu nhiên hoặc tỷ lệ lỗi
judge toàn miền. Không sửa gold/requiredClaims/judge outputs hoặc tính một bảng
Strict thủ công mới để tuyên bố Adaptive thắng. Judge vẫn PROVISIONAL_UNCALIBRATED;
temperature0 không bảo đảm completeness/correctness. T116quality cònOPEN.

### Usage và thời gian warm workflow

| Condition | Qwen calls | Prompt tokens | Output tokens | Median / p95 giây |
|---|---:|---:|---:|---:|
| N |74|941.060|16.721|24,39 /68,77|
| T_OLD |90|1.004.990|23.111|26,53 /63,60|
| A_OLD |80|911.991|19.855|21,23 /76,58|
| T_NEW |89|947.322|27.124|24,91 /87,69|
| A_NEW |79|863.877|23.875|20,13 /91,02|

Tổng4.669.240prompt+110.686output tokens,0thinking. Latency lấy trace total,
không gồm cold model/index init/hash/runner overhead; p95 nearest-rank trên12,
không kết luận nhanh hơn từ median. Local embedding ở workspace là CPU; không
đổi hardware/model giữa conditions. Empirio usage báo tổng0,14532914USD, chỉ là
upstream-reported query cost, không invoice hoặc chi phí DeepSeek/embedding.

## 4. Verification và disposition

TDD RED→GREEN cho typed bundle override, reduced judge cap, sample/plan lineage,
condition dispatch và local preflight failure trước reservation. Focused39PASS,
root2939PASS/1existingStarlettewarning (174,51s); RuffpackagesPASS/mypy258filesPASS.
Source snapshot bảo toàn untracked code, không giả Git HEAD đủ tái lập; không
stage/commit/push hoặc sửa old frozen reports/reservations/artifacts.

Raw outputs tại `tmp/t129/live-20261015/`; generation/judge COMPLETE, all input
hashes421/fresh snapshot/412wirecall lineage/120judge-stage replay offline PASS.
Không có source/prompt/scorer drift. Source audit ban đầu pilot-114/T_OLD:
draft đúng15tín chỉ theo
2014Điều13(2)(b) nhưng verifier đòi coverage E2 là Điều20(1) về đăng ký học kỳ,
nên chuyển sang abstention. Đây là một ví dụ lỗi question–evidence obligation,
chưa phải tỷ lệ chung hay quyền sửa prompt trong batch. Cần phân nhóm toàn pilot.

T129 đóng measurement với negative/no-gain result, không đóng T109/T116quality
hoặc final evaluation. Giữ T128active vì sửa semantic defects có chứng cứ, không
quay lại known-wrong edges cho điểm cao hơn. Không thêm reranker/router/GraphDB,
re-embed toàn bộ hoặc mở lại failed profiles. Next plan tách shared answer-contract
bottleneck, same-unit offline ranking diagnosis và judge qualification. Không
coi đề xuất đơn giản hóa contract là đã duyệt thay quality gates hoặc đã code.

Pre-judge [source audit](t129-prejudge-source-audit-20261015.md) đã chốt một lỗi
released claim ở146(T_NEW/A_NEW: giới hạn thời gian chương trình thứ nhất bị đổi
thành thứ hai), cùng các false completeness demands ở114/094. Không sửa outputs
hoặc scores theo audit. Dù judge có điểm tăng, cần đối chiếu xem gain có dựa trên
unsupported claim này không. Pilot chưa có forced internalHybrid control, nên
A_NEW−nativeHybrid không tách riêng được lợi ích router/Hierarchy khỏi khác biệt
Hybrid kernel/unit; full branch ablation là dependency của superiority claim.
