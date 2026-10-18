# T111A — contract QC offline và phiếu rà candidate

13/10/2026, triển khai phần QC củaT111 do user yêu cầu. Không đổi kiến trúc,
candidate schema/scorer hay điều kiện T111/T116/T117. Thay kiểm ad hoc bằng API
thuần có tests, CLI chỉ orchestration. Đây không là gold validator ngữ nghĩa.

## API / inputs

`audit_candidate_cases(cases, schema, sources, canonical_hashes, prior_cases=())`
trả report typed: issues theoindex/caseId/path/severity, case summaries, metrics,
coverage và duplicate groups/pairs. Schema Draft2020-12 giữ nguyên trên disk;
schema sai làconfigurationerror; instance sai được báo theo từngmẫu, không bỏ
khỏi denominator. Không fetch `$ref` ngoài schema, không filesystem/network
trong pureAPI. Schema hiện hành không córemote refs.

Evidence kiểm doc/node/canonicalpath/hash/page nằm trong khoảngnode và quote
khớp nguyên văn hoặc chỉ khác whitespace trong canonical resolver text. Ghi
matchmode LITERAL/WHITESPACE_NORMALIZED riêng; không loại dấu/đổi case/con số.
Trang đúng metadata không chứng minh quote thực nằm trên trang scan; PDF visual
review vẫnPENDING. Claim IDs/evidence IDs unique; từngsupportOption AND-group
không được danglingreference. OR alternatives không bị gộp thànhAND.

Production lookup dùng explicit Clean Tree `aggregate_articles=False`; không
lấy quote trong child/sibling để credit node được dẫn. Report JSON camelCase,
typed Python API snake_case. Coverage counts chỉ trên rows hợp schema;
rows sai vẫn giữ tổng mẫu số và issue theo index. `sourceScope` là proxy theo
số evidence/documents, không xác nhận số passage ngữ nghĩa: nhiều quote cùng
node có thể tạo cờ cần rà dù nhãn hiện tại đúng, tuyệt đối không tự sửa nhãn.

## Issues và giới hạn

BLOCKER: schema/integrity/reference/duplicateID lỗi. REVIEW: scope nhãn khác
số nguồn, quote cầnwhitespace normalization, exactduplicatequestions/families,
heuristic token-overlap đáng rà, giao với dữ liệu phát triển. TokenJaccard>=0,85
chỉ tìm cặp đáng ngờ, không xác nhậnsemanticduplicate, không loại câu/tuning.
Ngưỡng lọc cặp không làquality acceptance. C1/C2 semantic support/applicability/
arithmetic/completeness chưa kiểm; C3 counts không tự chứng minh đại diện.

INSUFFICIENT_EVIDENCE không bị coi làsai vì không cóevidence; đúngschema vàsearch
plan vẫn cần biên bản tìm âm tính trêncorpus đãkhóa. CLARIFICATION cần người rà
xác nhận facts thiếu ảnh hưởng đáp án. Không ép3answer axes cho các câu này.

## Packet / safety

`prepare_benchmark_qc` chỉ đọc explicit repository JSON/JSONL/Markdown paths,
schema/corpus locked paths; từ chối `.env`, outside/symlink, wrong extensions,
output broadroot/existing directory. Viết folder mới dưới`tmp/t111/` hoặc run
directory dưới`tmp/`, không update source/candidateStatus/manifests cũ.
Report, issues/review-packet, PENDING review-sheet và manifest giữ SHA input,
schema/Tree/3PDF/standards/protocol/exposure ledger/code. Không providers/env.

Usage records typed; paths provenance chỉ cho JSON/JSONL/Markdown trong repo,
đều hash snapshot và kiểm drift trước output. Không cho `.env`, symlink/junction
hoặc đường dẫn ngoài repo. SHA code trong manifest gồm hai module QC/packet,
không là fingerprint toàn bộ runtime/dependencies; lockfile quản lý dependency.

Usage ledger làattestation có provenance, không chứng minh chưa từngexposed.
Omitted/UNKNOWN ledger không được hiểu làheld-out. Source300hiện hành ghi
DEVELOPMENT_REUSED theoREADME/history, không khẳng định300đã chạy inference.
Record nguồn đãdùng ở cấpdataset khác với subset IDs thựcchạy. Dùng prior_cases
để kiểm exactquestions/sharedfamily; ID bằng nhau ởhai dataset không tự làleak.

Mỗi review row cócasehash; C1/C2/PDF/duplicate review/negative-search PENDING,
reviewer null, disposition PENDING. Không cócodepath tự cấp HUMAN_REVIEWED/GOLD
hay READY_FOR_FINAL. `readyForFinal=false`, `heldOut=false`, `humanReviewed=false`;
điều kiện reviewer/final split lock làtaskT111B riêng.

## Verification

Offlinetests schema invalid/duplicateIDs/family/normalizedexact/nearquery,
missingnode/doc/path/hash/page/quote, AND/OR/danglingrefs, insufficient/clarification,
safe paths/nooverwrite/noenv/network/manifest unchanged. Corpus testkhông gọiLLM;
realQC trên300 córeportdenominators/issueIDs vàlist ưu tiên người rà.
