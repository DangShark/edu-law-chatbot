# ADR-0092 — Full-source review và immutable graph release T128

15/10/2026. **ACCEPTED_USER_DELEGATED_DATA_CORRECTION / ACTIVE_VERIFIED.**
Supersedes runtime pointer và giới hạn coverage của ADR0091; giữ nguyên hồ sơ
T127 và mọi frozen experiment. Không thay kiến trúc Adaptive, model hay scorer.

## Quyết định

User giao primary assistant trực tiếp rà hết 2.560 cạnh chưa được rà riêng, toàn
node và các thành phần liên quan, cho phép sửa và lưu graph mới. Sau khi đọc đủ
1.513 source packets, 315 scope quotes và rà predicate/node/alias, publish riêng
`bookrag-aiteamvn-2048-v1-full-reviewed-20261015` và chuyển config runtime sau
kiểm thử/audit/consumer. Không outsource semantic review hoặc gọi API LLM.

Ledger có 3.667 node + 6.390 cạnh; 2.726 cạnh ngữ nghĩa rà theo nguồn, 3.664
ownership kiểm identity/mapping, không coi là quy tắc pháp lý. Sửa 38 node,
ngừng dùng 6 node, loại thêm 179 cạnh, đổi loại/hướng 3 cạnh. Cộng 7 cạnh loại
T127, serving còn 3.661 node và 2.540 cạnh ngữ nghĩa. Giữ rejected records trong
raw graph để audit, loader loại chúng khỏi serving. Không tự sửa bất thường
literal của chính quy chế hoặc suy diễn văn bản pháp luật.

`REGULATES` theo ADR0013 là quan hệ normative thực sự, không generic topic.
Giữ Tree/family/mapping khi loại heading/catalog-only edges. `APPLIES_TO` có
thể mô tả scope ngoại lệ của toàn provision, không tự suy ra mọi nghĩa vụ chính
áp dụng dương tính. Tất cả patch gắn ID/hash/nguồn, không dùng benchmark case ID.

Re-embed đúng 28 label inputs bằng pinned local AITeamVN encoder; giữ các hàng
khác/family vectors và Tree/citation/mapping/crosswalk nguyên. Shared atomic
publisher kiểm release trước rename; parent/original bundles bất biến. Modern
runtime/eval lấy pointer từ config; old hardcoded historical helpers không được
dùng để freeze thí nghiệm mới. Chi tiết nguồn, source caveats, tests và receipts:
[T128 report](../operations/t128-full-graph-review-20261015.md).

## Hệ quả và giới hạn

Full source review là do AI được user ủy quyền, không phải human legal
certification hoặc toàn bộ PDF đã được chứng nhận nguyên văn. Có literal source
ambiguities và ba editorial variants của Tree cần giữ cảnh báo. Structural PASS
không thay cho semantic review; semantic review cũng không thay phép đo retrieval
và answer quality. Không promote failed/off prototypes hoặc claim vượt baseline.

Rollback về bundle T127 bằng config và restart API, không sửa artifact cũ. Mọi
benchmark sau cần freeze mới; so sánh công bằng cùng graph release khi liên quan.
