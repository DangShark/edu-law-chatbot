# T133 — Rà Entity–Tree mapping theo release T128

15/10/2026. User đã duyệt review và sửa lỗi mapping; không duyệt batch model mới.

## Phạm vi

Parent active: `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015`.
Graph/Tree/source evidence T128 là đầu vào, không sửa ngược bundle đã khóa.
Mapping là source occurrence/provenance, không phải một assertion rằng mọi nghĩa
vụ của provision áp dụng dương tính cho entity. Không bổ sung semantic edges,
không retarget mapping chỉ để đẩy điểm retrieval; không dùng benchmark làm nguồn.

## Kiểm bắt buộc

1. Đủ3views graphToTree/treeToGraph/nativeGlobalTreeToGraph, exactpair sets,
   duplicate/dangling/cross-document/native-global/source_ids và structural
   provision/document identity. Kiểm unmapped entity có policy, không bắt mọi
   Tree heading phải có entity hoặc mọi keyword phải có mapping.
2. LEGAL_CONCEPT/APPLICABILITY_SCOPE mapped-node sets bằng evidence-node sets;
   quote/offset/page nguồn phải đúng. Đây chỉ là integrity, không semantic proof.
3. Đối chiếu với T128 per-node source review đang áp dụng; phân biệt kế thừa và
   fresh reading. Primary rà multi-source,38repaired và6retired cùng findings;
   mọi sửa cần lý do/source/old-new/hash. Retired raw mapping có thể giữ để replay
   nhưng không được xuất hiện trong active consumer hoặc làm entity seed.
4. Kiểm family/source resolver/vector ownership của consumer thật và Hybrid/
   Hierarchy/commonbaseline cùng activeconfig. Không đổi encoder inputs thì
   không re-embed; nếu đổi dùng pinnedAITeamVN, giữ các rows không bị ảnh hưởng.

## Release và giới hạn

Nếu có lỗi dữ liệu xác nhận, publish artifact mới qua staging/validate/hash,
không ghi đè T128 hoặc frozenT132C; activate chỉ khi compatible, córollback.
Nếu chưa tìm lỗi mapping, giữ nguyên byte và ghi audit receipt đầy đủ; không
gọi artifact unchanged là mapping mới đã sửa. Bất thường nghĩa entity ngoài
phạm vi mapping ghi riêng, không âm thầm sửa luật hoặc mở graph redesign.

Không LLM calls, không token keys/.env. Tests lỗi trước implementation, không
skip/hạ assertions. AI review không là human legal certification; kỹ thuậtPASS
không chứng minh mọi nghĩa đúng hoặc Adaptive đã vượt baseline.
