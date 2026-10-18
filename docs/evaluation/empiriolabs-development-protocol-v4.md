# Protocol development EmpirioLabs v4 — consolidation trước thử nghiệm

12/10/2026, Asia/Saigon; ADR-0063/0064/0076.
**TECHNICALLY_FROZEN_FOR_REVIEW; FULL_PROTOCOL_APPROVAL_PENDING; LIVE_BLOCKED.**
User duyệt đổi thứ tự task, chưa là phê duyệt mọi tolerance/statistical choice.

## 1. Dataset, exposure và mẫu số

Source `data/benchmarks/gold-300-candidates-v1.json`, SHA256
`ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
Đã dùng phát triển, không held-out/human gold. Seed20261008; cùng50caseIDs và
50families của v3:13DIRECT/10SYNTHESIS_COMPARISON/22SCENARIO_CALCULATION/
2CLARIFICATION/3INSUFFICIENT_EVIDENCE. 45grounded/5non-grounded; mỗi4method50rows.
Không loại workflow errors/abstentions sai khỏi grounded denominator.
V1/v2 sample khác source trước sửa pilot-005; giữ hashes lịch sử, không overwrite.

## 2. Methods và retrieval conditions

B1 native Dense, B2 native Dense+BM25+RRF, B3 native entity/KG traversal,
cùng kho512chunk/parts. B3 không dùng dense query encoder/BookRAG fallback.
Adaptive actual LLM router → Hybrid164article hoặc Hierarchy/BookRAG726family;
không force route hoặc lấy oracle/best branch. Hierarchy-only là ablation riêng.

Ba canonical documents; encoder AITeamVN/Vietnamese_Embedding revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`,1024dims,L2,max2048,no prefix.
Giữ vectors/KG/Tree/Graph/Mapping. Native top_k100; Hybrid20candidates/lane/requested
doc, RRF dense1/lexical10; BookRAG planner hiện hành. Không equal-search-budget;
khác granularity512/164/726 phải báo, không credit toàn node từ part thiếu text.

## 3. Common heading/context

Policy `canonical-article-heading-fragment-v1` source-bound của ADR-0064 áp dụng
mọi method/Adaptive route sau native selection, trước grounded clarification/
generation/verifier. Chỉ fragment heading của đúng canonical Điều; không thêm
body/neighbor/sibling/full article, không đọc gold/answer hoặc rerank parts.
Không heading-only unit hoặc ghép parts; text/ranks/native IDs giữ nguyên.
Cap36000UTF8bytes gồm heading; unit quá budget bị bỏ nguyên, không cắt/backfill.
Đây là heading-only source expansion, không native unmodified-generation hoặc
bảo đảm metrics không thay. Giữ raw hits/context/metric view riêng; score và
judge dùng đúng presented text thực tế. Policyhash nằm trong common profile.

## 4. Generation/verifier và provider

EmpirioLabs `qwen3-5-4b`,revisionUNKNOWN,temperature0/thinkingfalse/webfalse,
timeout240s/transportRetries0. Common generation/verifier/repair DEEP_NON_THINKING,
max16384; decision1024/planner1024/fast8192/rerank2048/support4096; rerank/support
DISABLED. Router/escalation của Adaptive thật, native baselines không BookRAG fallback.

Giữ common guards/clarification/correction/max2semantic repair hiện hành, full
source/citation validation. Default answer profile LEGACY; T109 premise/source
review experiments chưa promote, không tự bật vào comparison vì code đã tồn tại.
PRE_VERIFIER diagnostic, POST_VERIFIER chính; schema/provider errors là ERROR,
không missing legal evidence. Lưu selected context/draft/attempts/usage/latency/
error ở từngstage; không lấy stage/answer tốt nhất từngcase. Những lỗi đã biết
giữ trong denominators; cấu hình legacy không tự có chứng nhận readiness.

## 5. Metric/judge

Scorer2.2-fragment-visible-context SHA256
`d514c5753073b41b8ef1aa21d51337bf69b118c6b6a3e6ac57df80676b29df0d` giữ nguyên.
Recall@5 chính,MRR@5 bổ sung; full selected-context recall/bytes/units/usage/time
diagnostic. Heading presence không thay body support. Grounded errors/no-answer
không drop; non-grounded retrieval/answer axes N/A, behavior báo riêng.

Judge official DeepSeek `deepseek-flash`,temperature0/max2048,revisionUNKNOWN,
frozen rubric/prompt và exact-input dedupe ADR-0055. Citation/Reasoning/Conclusion
0/1, StrictAND; judge failures INCOMPLETE, không bỏ rows. Blinded method names;
T116 human calibration chưa đạt, no live judge trong freeze. Không dùng score
judge online chọn answer, không đổi model/rubric theo method thua.

## 6. Thống kê và review còn thiếu

Đề xuất giữ v3: paired family bootstrap10000/seed20261010,CI95%;6primary
contrasts (3baselines × Recall@5/Strict), Bonferroni percentileCI99,1667%.
Đây là bootstrap uncertainty proposal, không phép bảo đảm exact coverage; cần
user chốt trước outputs và implementation/review T124. Subgroups diagnostic;
không khám phá rồi chọn metric/case type thuận cho Adaptive.

Point-estimate win: hai delta dương; superiority cần reviewed held-out human
gold, calibrated judge, paired completeness và uncertainty hỗ trợ. Dev dù đạt
point estimates không chứng minh tổng quát hóa. Không hứa Adaptive sẽ thắng.

Review checklist T110E:

- [ ] User chốt unit/search-budget adaptations và common pipeline condition.
- [ ] User chốt bootstrap/multiple-comparison proposal trước scores.
- [ ] T109/C1 readiness + T115 live parity đạt, không từ technical freeze.
- [ ] T116 labels/tolerances/calibration gate trước final judge.
- [ ] T111 held-out human approval trước final, development50 không thay thế.

Freezer v4 tại `tmp/t110/protocol-v4`, same IDs/sample/scorer/common-policy hashes
v3; status machine DEVELOPMENT_PROTOCOL_PENDING_REVIEW. Không dùng reviewed/live
flags chỉ vì user đã duyệt thứ tự làm việc. T110 chưa đóng trước full review,
T117 chưa mở; T118–120 không triển khai trước C2. Giữ v1/v2/v3/history nguyên byte.
