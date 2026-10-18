# T132C — Phân rã N/H/T/A trên graph T128 và LEGACY

15/10/2026. User duyệt scope/envelope; [ADR0094](../decisions/0094-current-data-branch-contribution-measurement.md).
Đây là một lượt mới, không resume/reset/carry T121A/T129/T130C. Không thay
quality gate của candidate: ANSWER_LED_V1 vẫn OFF/INCOMPLETE. Không sửa gold300.

## Câu hỏi và điều kiện cố định

N: native Hybrid (dense+BM25+RRF), H: Hybrid nội bộ ép nhánh, T: Hierarchy ép
nhánh, A: Adaptive router thật. N−H kiểm implementation/unit; H−T kiểm tính bổ
sung nhánh; A−H/A−T kiểm lợi ích router nhưng không là causal labels từng câu.
Cả bốn fresh analysis/common LEGACY generation/verification/repair, cùng DEEP
non-thinking. Forced H/T không fallback; A giữ escalation production. Không dùng
gold/route oracle vào runtime. N/H/T khác đơn vị chunk/article/family phải báo rõ.

Graph bundle `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015`,
manifestSHA256 `4373e982c300143847841d761094d8c2feb6a0cd53d38e40545c1c328ef124e5`;
Tree `fd8e0d00d2deff68d1b02ed63f9783b2769b725d4175866477881efb5b373e44`.
AITeamVN revision `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`,1024/L2/no-prefix/
max2048; không rebuild/re-embed. Baseline inputs kiểm hash/crosswalk cùng Tree.
Qwen3.5-4B Empirio alias qwen3-5-4b,temp0,thinking/webOFF; DeepSeek official
deepseek-flash,temp0/thinkingdisabled cho saved judge. Revision API UNKNOWN.
Timeout240s/retries0; role budgets1024/1024/8192/16384/2048/4096, disabled rerank/
support/research profiles. Context selected text≤36.000UTF8bytes, không đồng nghĩa
wire prompt/token bằng nhau. Giữ source/arithmetic validators/repairs LEGACY.

## Sample, thứ tự và giới hạn

Exact reused development50,45grounded/5behavior; sampleSHA256
`3dc93dd7079490397c220c248deef137b78265c7ad3159d9094501523526d7fb`.
Giữ metadata-only ordering/smoke selection của `ablation_pairs`,seed20261014,
không chọn theo điểm. Sample đã exposed nhiều lần, không gọi held-out.
Khóa24source-audit pairs bằng seed20261015,6/method từ sorted IDs trước inference.

Fresh root `tmp/t132c/`: smoke8≤256Qwen, conditional development200≤6400Qwen;
≤32calls/workflow,8h/batch; saved360stages≤720DeepSeek attempts,≤2/unique input,
8hjudge. Physical START write-ahead, correction/errors đều tính, no retry case/
carry/resume/reset/cap transfer. Một thư mục khác không cấp quyền rerun.
Không inference ngoài envelope; smokeFAIL thì development/judgeNOT_RUN.

## Gate và dữ liệu lưu

Preflight không credentials: test/lint/types, source/index/baseline/gold/profile/
file-set hashes, sample/pairs, source ownership/bridge, LEGACY/defaultOFF.
Freeze/source snapshot riêng trước live, không .env/keys/checkpoints/cache trong
archive. Giữ raw/seals cũ; không mutate source trong live. Tái dùng evaluation
owners hiện có, không sửa T130C stdin vì T132C không dùng audit tương tác mỗi slot.

Smoke đủ8settled, đúng methods/common profile, trace/attempt/source/budget parity,
≥1grounded draft mỗi method. PASS_DIAGNOSTIC_ONLY không là qualityPASS. Handled
model schema/verdict ERROR là outcome; không chặn chỉ vì phương pháp trả sai.
Fatal: source/file-set/profile/model drift, config/auth400/401/403/404, unexpected
exception, disabled-role calls, cap/deadline,3transporterrors liên tiếp hoặc không
audit được lineage/source identity. Dừng giữ NOT_RUN; không vá rồi chạy tiếp.

Lưu cases/attempts/workflows/manifest, initial/final/forced routes, raw selected
context và after-gate context, PRE/POST/repair/error diagnostics, token/time/model;
không credential/header/error-body. Generation/judge seal exact inventories.
Judge chấm saved inputs mù method, exact prompt dedupe có lineage, missing draft
vẫn theo scorer hiện có, judgefail giữ unknown/INCOMPLETE. Không selective rejudge.

## Metrics và quyết định đã khóa trước output

Primary: **raw selected-context Recall@5** (trước answerability gate) và Strict
POST=Citation∧Reasoning∧Conclusion trên45grounded, kể cả workflowERROR/non-answer.
Retrieval dùng scorer requirement groups hiện có. Các case chưa chạy/mất raw
snapshot giữ unknown; không tự gán retrieval0 hoặc loại khỏi denominator.
Gated Recall/MRR, rawMRR/contextcoverage, PRE/POSTloss, ERROR và behavior5 là
secondary. Báo raw và gated tách biệt; không sửa nghĩa primary của T121A/T129.

Sáu primary contrasts A−N,A−H,A−T ×2metrics, family paired bootstrap10.000,
seed20261010,CI95% và Bonferroni99,1667%. Không đổi metric/contrast sau điểm.
N−H/H−T/bothcorrect/Honly/Tonly/bothwrong/oracle/bỏlỡ là diagnostics, không
superiority claims riêng. Oracle chỉ là post-hoc dư địa, không router thật.

T132B disposition: judge LEGACY **PROVISIONAL_UNCALIBRATED**; không mở profile
judge mới. Primary trực tiếp source-audit24random pairs (POST và PRE nếu khác)
trước đọc scores, method labels ẩn; nguồn có thể lộ cấu trúc retriever nên chỉ
mù tên method, không double-blind. Sau đó rà targeted disagreements/omissions,
ghi riêng không gộp thành random rate. Audit có output hash/claim/source pointers,
không sửa gold/automatic scores. AI audit không human legal certification.

Acceptance: đủ dữ liệu/lineage/denominators và report đóng góp/giới hạn để ra một
quyết định. Không đòi Adaptive thắng để PASS hạ tầng, không suy superiority từ
point estimate/provisional judge/reuseddev. Nếu T không có bổ sung so H, không
tiếp tục router tuning mù; nếu cả hai nguồn đủ nhưng đáp sai, ghi shared
bottleneck. Chỉ đề xuất tối đa một hướng tiếp có bằng chứng; không auto thực hiện.
Final B1Dense/B2Hybrid/B3Graph/Ours vẫn cần protocol/exposure riêng.
