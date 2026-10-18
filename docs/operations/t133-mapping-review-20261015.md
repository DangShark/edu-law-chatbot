# T133 — Rà mapping theo Graph/Tree T128

15/10/2026. **COMPLETE / NO_MAPPING_CHANGE_REQUIRED / ACTIVE_T128_VERIFIED.**

User yêu cầu rà mapping và sửa nếu có lỗi. Đã kiểm toàn bộ mapping đang được
config/runtime dùng; **chưa phát hiện lỗi mapping xác nhận cần sửa**. Giữ nguyên
byte và release T128, không tạo một “mapping mới đã sửa” khi không có thay đổi.
Đây không phải chứng nhận không còn lỗi hoặc Adaptive đã tăng điểm.

## Artifact và scope

Active bundle: `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/`.
Mapping thực dùng: `source/mapping.json`, không phải processed mappingv4.2/v5.
Graph `source/graph.json`, native Tree `source/trees/`, citationTree
`citation-tree.json` khớp cleanTreev1.1. Config `configs/retrieval/bookrag-v1.yaml`
không đổi. Spec [T133](../specs/t133-mapping-review-v1.md).

MappingSHA256 `5591AE35FE6E28460E752CB487BD7DD21E716F74586277B69AF4DA83D97D19B7`.
ManifestSHA256 `4373E982C300143847841D761094D8C2FEB6A0CD53D38E40545C1C328EF124E5`.
Không so phiên bản theo tên: đã replay quyết định T128 từ đúng parent T127,
kiểm source/current entity record hashes cho từng pair và native/citation identity.

## Kết quả kiểm toàn tập

| Hạng mục | Số lượng / kết quả |
|---|---:|
| Raw Graph entities có mapping | 3.667/3.667 |
| Raw entity–Tree pairs | 3.979 |
| DOCUMENT / PROVISION pairs | 3 / 1.475 |
| LEGAL_CONCEPT / APPLICABILITY_SCOPE pairs | 1.791 / 710 |
| Forward / reverse / native-global reverse | Khớp toàn bộ |
| Duplicate / dangling / sai document / stale T128 source binding | 0 findings |
| Active serving pairs | 3.970 |
| Mapping raw của entity đã retire | 6, chỉ lịch sử |
| Document-root pairs không làm context leaf | 3 |
| Mapped Tree records | 1.478 |
| Tree records không cần entity riêng | 29 CHAPTER + 6 DOCUMENT_PART |

3.979−6−3=3.970 không phải mất9 bằng chứng. Loader loại6entity đãREJECTED
khỏi active catalog/mapping/vector seeds/semantic edges; baDOCUMENT vẫn phục vụ
graph identity nhưng không làm evidence leaf.35heading còn trong Tree và cấu
trúc/family, không phải35đoạn luật bị mất.1.475provision đều có own-source mapping.

LEGAL_CONCEPT/APPLICABILITY_SCOPE mapped-node sets khớp evidence-node sets.
Kiểm source_ids/globalID, doc, provision hierarchy, offsets/quotes và source
review lineage; không dùng quote containment làm bằng chứng pháp lý đúng nghĩa.
Kết quả integrity đầy đủ ở `alignment.json`, mỗi pair có hash entity/source,
review basis và consumer policy. Report không tự cấp freshSemanticApproval.

## Rà trực tiếp và kế thừa review

Primary trực tiếp đọc247entity ưu tiên/559pairs: toàn203entity đa-nguồn (515pairs)
và các38repaired/6retired ởT128 (priority union, không cộng trùng). Đọc đủ từng
entity type/current label, mọi node nguồn, quote bằng chứng không cắt và scope
metadata; whitespace xuống dòng chỉ chuẩn hóa lúc hiển thị. Ranges0–246/hash
được khóa trong `configs/data/bookrag-mapping-review-20261015.json`.

Các binding còn lại được kiểm/replay với **review node–nguồn T128 đã có**, không
gọi đây là fresh independent semantic adjudication toàn3.979pairs. T128 sửa
label/modality/scope metadata nhưng nguồn occurrence không chuyển chỗ; không
vì entity được đổi tên chính xác hơn mà phải retarget sang đoạn khác.
AI review không chứng nhận chuyên gia pháp lý hoặc visual-review lại mọiPDF.

Các điểm đã phân xử riêng:

- 6retired entities vẫn giữ raw mapping để truy vết; không xóa hoặc tái kích hoạt.
- 2014Điều7(2) nói “không có học phần giáo dục thể chất”: concept mapping đúng
  nơi đề cập phủ định, không khẳng định nghĩa vụ thể chất áp dụng dương tính.
- Cùng concept Khiển trách/Cảnh cáo xuất hiện ở khoản sinh viên và cán bộ coi thi
  vẫn có thể cùng entity; mapping không cho phép chuyển điều kiện giữa chủ thể.
- Concept kỹ năng bổ trợ2022 có own occurrences ởĐiều2/38;Điều5(2)(g) được biểu
  diễn riêng bằng Học phần điều kiện/provision. Không thấy Tree clause bị thiếu.
  **Chưa chứng nhận exhaustive all-mentions:** contract hiện không gắn mọi lần
  xuất hiện từ khóa vào mọi entity trùng tên; không tự thêm pair bằng keyword.
  Đây là giới hạn độ phủ, không là bằng chứng mapping hiện tại sai hoặc recall
  tối ưu. Mọi mở rộng coverage sau này cần source decision và phép đo riêng.

## Consumer và embedding

Đã khởi tạo thật load_bundle → EmbeddingStore → PaperStyleRetriever, không gọi
query LLM hoặc encoder/network.1.513own-source resolutions đạt;1.475provisions,
726families,3.658active non-document entity vector lookups và3.661active graph
nodes/2.540semantic edges. Mọi active mapped source có family và mọi active
non-document entity có ít nhất một family.6retired không lọt vào active consumers.

Mapping/Graph/Tree/encoder inputs giữ nguyên: **không cần re-embed**. Vẫn dùng
AITeamVN/Vietnamese_Embedding revision`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`,
1024/L2/no-prefix/max2048. Không tải model mới, không đổi indexHybridv1.3,
Qwen/DeepSeek/prompts/router/gold/scorer hoặc frozenT132C outputs.

## Implementation và verification

Offline owner `rag_engine/retrieval/bookrag/mapping_audit.py` bổ sung accounting
ba views và T128 replay/source binding; không thay serving loader hoặc runtime
policy. Generated receipts chỉ ở `data/reports/t133-mapping-review-20261015/`.
Primary decisions do người thực hiệnAI soạn trong config, không do auditor suy
ra từ matching. Không tạo alternate retrieval/mapping system.

TDD: lỗi thiếu module RED →23PASS với existing dataaudit; mở thêm writer/sai
inherited-status assertions RED5 →25PASS. Mutation trong memory bỏ node-replay
guard làm đúng test phảiFAIL; sourcefilesystem không bị mutate. Typecheck phát
hiện thiếu annotation cho packets, đã bổ sung, không nới types/test assertions.
Root: **3.028PASS/1existingStarlettewarning,182,10s**. Ruffrag_enginePASS;
mypy3sourcepackages **264filesPASS**; bookrag-verifyPASS.20protectedbundle/
canonical hashes và47protected/historical hashes nguyên. T132Csmoke/dev/judge
rawseals kiểm hash lạiPASS, không reset/rejudge hoặc sửa score. NoAPIcalls.
Một read-only diagnostic ban đầu gọiPython ngoàiuv bị thiếu module; đã gọi lại
đúnguv environment, không sửa code để chữa sai interpreter.
Chi tiết ở `verification-seal.json`, không dùng kế hoạch làm bằng chứngPASS.

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/retrieval/test_mapping_audit.py packages/rag_engine/tests/retrieval/test_bookrag_data_audit.py -q -p no:cacheprovider --basetemp=tmp/t133-tests-fresh
uv run --locked --offline edu-law-rag bookrag-verify
```

Không stage/commit/push hoặc xóa cache/thay đổi người dùng. Bản T128 và các hồ sơ
đo cũ vẫn nguyên. Source code auditor mới làm file-set cho lần freeze kế tiếp
khác trước; tái lập T132C bằng snapshot đã khóa, không sửa seal để che drift.

## Disposition

Không có mapping corrections được xác nhận trong phạm vi đã kiểm, nên giữ
mapping/bundle/config hiện hành; không cần publish release hoặc restartAPI.
Task sửa lỗi có điều kiện được đóng bằng disposition NO_CHANGE_REQUIRED sau
verification, không giả đã sửa dữ liệu. Chưa có phép đo chất lượng mới.
Sau khi nghiệm thu T133, quay lại quyết định sauT132C; chưa tự triển khai
ANSWER_LED hoặc mở batch live mới.
