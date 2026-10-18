# Protocol development EmpirioLabs v3 — common canonical heading

11/10/2026, Asia/Saigon. Theo ADR-0063/0064 và T110D.
**HEADER_POLICY_USER_APPROVED; FULL_PROTOCOL_REVIEW_PENDING; NO LIVE OPT-IN.**

## 1. Nguồn và mẫu

Dataset `data/benchmarks/gold-300-candidates-v1.json`, SHA-256
`ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
pilot-005 đã sửa theo khoản1–2 Điều22/PDF canonical, không theo scores.
Nguồn300 vẫn development đã tiếp xúc, không held-out/human gold.

Giữ sampling policy seed20261008,50câu/50families:13DIRECT,10SYNTHESIS_COMPARISON,
22SCENARIO_CALCULATION,2CLARIFICATION,3INSUFFICIENT_EVIDENCE. Kiểm IDs/families
bằng v1/v2; nội dung snapshot mới phản ánh sửa pilot-005, không sao chép byte
sample cũ để che source drift. Mỗi method50rows;45grounded giữ mọi no-answer/error,
5non-grounded retrievalN/A. Không bỏ câu hoặc chọn theo output.

## 2. Methods, units và search depth

B1 Native Dense, B2 Native Dense+BM25+RRF, B3 native entity matching/KG traversal
cùng kho512chunks/parts. Adaptive giữ router thật → Hybrid164article units hoặc
Hierarchy/BookRAG726family catalog; không thay bằng BookRAG-only. B3 empty không
fallback; Hierarchy-only vẫn là ablation riêng, không runner chính.

Giữ corpus3canonical documents và AITeamVN/Vietnamese_Embedding revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`,1024dimensions,L2,maxLength2048,no prefix.
B3 không dùng dense query encoder. Không sửa/rebuild native vectors, KG hoặc
Tree/Graph/Mapping; retrieval text/ranking/candidate breadth giữ cấu hình v2.

Native top_k100/candidate breadth100; internal Hybrid candidateLimit20 mỗi lane/
requested doc, weightedRRF dense1/lexical10; BookRAG/planner hiện hành. Đây **không
là equal-search-budget experiment**. Giữ khác granularity512/164/726 và báo
final-context coverage, bytes/units/usage/latency cùng Recall@5/MRR@5.

## 3. Common presentation — phần đã được user duyệt

Policy `canonical-article-heading-fragment-v1` dùng source fragment đầu của đúng
Điều canonical, thêm khi text unit chưa có fragment đó. Chỉ heading fragment;
không thêm paragraph mở đầu/khoản/điểm/sibling/full article. Không đọc gold,
question, reference answer hoặc judge để quyết định phần thêm.

Áp dụng **sau selection gốc**, trước grounded clarification/generation/verification,
cho B1/B2/B3 và cả hai route Adaptive. Không tạo heading-only ranking unit,
không ghép native parts hoặc đổi thứ tự. Cùng cap36000UTF-8bytes gồm heading;
units không fit bị bỏ nguyên, không cắt hoặc backfill. Header theo từng unit có
thể lặp giữa units, làm tăng overhead và thay visibility của text nối giữa parts;
không tuyên bố adaptation không thể ảnh hưởng retrieval metrics.

Đây là post-retrieval **heading-only source expansion**, không phải text đã dùng
embedding, không là native unmodified-generator experiment. Raw native hits,
raw selected context và raw metric view giữ riêng để audit; output/metric/judge
dùng đúng text đã trình bày. Không thay raw/native body bằng canonical body.
Policy source hash khóa trong `commonWorkflowProfile`; drift phải bị từ chối.
Production web không bật callback comparison mặc định.

## 4. Common LLM pipeline và metrics

EmpirioLabs `qwen3-5-4b`,temperature0,thinking/webfalse,timeout240s,retries0.
Generation/verifier/repair cùng DEEP_NON_THINKING/max16384; decision/planner1024,
fast8192,rerank2048,support4096; rerank/supportDISABLED. Shared clarification,
generator, verifier, schema correction và tối đa2semantic repairs hiện hành.
Giữ attempts/context snapshots/PRE draft/POST response/usage/error; không lấy
stage hay answer tốt nhất theo case. Adaptive router/planner/escalation vẫn thật.

Scorer **2.2-fragment-visible-context giữ nguyên hash**, input là expanded text
thật được chọn cho LLM. Heading đơn lẻ không chứng minh body; full-source
fragments vẫn phải visible. Native ranking IDs vẫn chunk/partIDs. Raw metric
context chỉ diagnostic, không thay score chính hoặc relabel kết quả lịch sử.
POST_VERIFIER chính, PRE_VERIFIER diagnostic; no-answer/error giữ mẫu số.

Judge riêng: official DeepSeek `deepseek-flash`,temperature0,max2048, cùng frozen
rubric/prompt, blind methods, exact-input dedupe ADR-0055. Judge failure là
INCOMPLETE, không drop; human calibration T116 vẫn còn. Không gọi judge/live
trong lượt chuẩn hóa này. Không fine-tune/ACD/Modal hoặc fallback DeepSeek query-time.

## 5. Paired analysis và gates chưa được duyệt toàn bộ

Giữ đề xuất v2: family-paired bootstrap10000,seed20261010,CI95%; Bonferroni
percentileCI99,1667% cho6primary contrasts (3baselines × Recall@5/Strict).
T124 chưa triển khai; user xác nhận header policy không tự duyệt thống kê hoặc
unit/search-budget adaptations. Subgroups diagnostic khóa trước scores.
Point-estimate win cần delta cả retrieval/Strict dương; superiority cần reviewed
held-out human gold/calibrated judge/paired outputs/uncertainty, không suy từ dev.

Freeze mới `tmp/t110/protocol-v3`, giữ v1/v2 và kết quả cũ nguyên byte. Snapshot
status vẫn DEVELOPMENT_PROTOCOL_PENDING_REVIEW. T110/T115 full review, T109
provider/web receipts, T116 calibration và live opt-in riêng vẫn còn; không dùng
`--protocol-reviewed`/`--confirm-live-api` chỉ vì v3 đã được tạo.

[Quyết định](../decisions/0064-common-canonical-heading-presentation.md),
[receipt/audit](../operations/common-heading-presentation-20261011.md).
