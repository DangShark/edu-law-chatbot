# T128 — Rà toàn bộ Graph/Node và phát hành bản mới

Ngày: 15/10/2026. **COMPLETE / ACTIVE_VERIFIED.** Người dùng ủy quyền rà và sửa;
primary assistant trực tiếp đọc, quyết định và kiểm tra, không giao việc rà nghĩa
cho sub-agent hoặc API LLM. Đây là rà do AI thực hiện, không phải chứng nhận của
chuyên gia pháp lý. [ADR0092](../decisions/0092-full-source-reviewed-bookrag-graph.md).

## Kết quả bàn giao

Runtime `configs/retrieval/bookrag-v1.yaml` hiện chọn bundle mới riêng:

`data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/`

- `source/graph.json`: graph mới, giữ record bị loại với trạng thái `REJECTED` để
  truy vết; serving loader không sử dụng chúng.
- `source/full-review.json`: 10.057 quyết định, phủ 3.667 node và 6.390 cạnh,
  có ID, hash record gốc, hash nguồn, trang, lý do và patch nếu có.
- `source/full-review-notes.json`: các quyết định soạn trực tiếp, nhóm giữ/loại,
  nghi vấn đã giải quyết và phạm vi nguồn đã đọc.
- `source/vector-review.json`, `vectors.npz`, `manifest.json`: embedding overlay,
  lineage và hash. Tree/citation/mapping/crosswalk giữ nguyên byte so với T127.

Parent `bookrag-aiteamvn-2048-v1-reviewed-20261015` và original
`bookrag-aiteamvn-2048-v1` đều nguyên vẹn. Không ghi đè graph processed v4.2/v5,
nguồn trong `data/main_data/`, gold, scorer hoặc frozen outputs trước đây.

| Hạng mục | Kết quả |
|---|---:|
| Node được rà | 3.667/3.667 |
| Cạnh ngữ nghĩa được rà, gồm 2.560 cạnh trước đây chưa rà riêng | 2.726/2.726 |
| Cạnh ownership/identity được kiểm riêng, không coi là suy luận pháp lý | 3.664/3.664 |
| Node được sửa | 38 |
| Node ngừng sử dụng | 6 |
| Cạnh ngữ nghĩa loại thêm ở T128 | 179 |
| Cạnh ngữ nghĩa bị loại tổng cộng, gồm 7 ở T127 | 186 |
| Cạnh đổi loại/hướng đúng nghĩa | 3 |
| Node / cạnh ngữ nghĩa còn hoạt động | 3.661 / 2.540 |
| Quyết định còn `UNRESOLVED` trong phạm vi review | 0 |

38 node sửa gồm 28 nhãn và 11 scope metadata, có một node nằm ở cả hai nhóm.
Không cộng thành 39. Active semantic types: `REGULATES` 1.624, `APPLIES_TO` 723,
`DEFINED_IN` 88, `REFERS_TO` 95, `EXCEPTION_TO` 8, `SUPERSEDES` 2.

## Cách rà và phạm vi nguồn

Primary đọc đủ 1.513 source packets không cắt nội dung: toàn văn từng node nguồn,
nhãn/type của các entity liên quan, từng cạnh ngữ nghĩa với hai đầu và evidence.
Sau đó rà riêng toàn bộ 315 scope quotes, 136 cạnh định nghĩa và 166 ứng viên
tiêu đề ngắn. Node còn được kiểm loại, vai trò/chủ thể, phạm vi, modality và alias.
Alias hiện trùng tên khi casefold, không có tập đồng nghĩa riêng để chứng nhận.

`KEEP` được materialize sau khi primary hoàn tất đọc toàn bộ và chốt các ngoại lệ;
compiler chỉ gắn hash/coverage và áp dụng quyết định, không dùng quote-containment,
regex hoặc tên node để tự phán đúng nghĩa. Các quyết định giữ thông thường dùng
lý do theo cùng contract, không giả là 10.057 bài bình giải độc lập. Ownership chỉ
được kiểm membership/identity/provenance, không được nâng thành một quan hệ luật.

Đối chiếu PDF kế thừa 49 trang canonical đã xem ở T127; T128 xem lại các điểm
nghi vấn, trong đó có 2010 trang PDF 31, scan 2022 trang PDF 49 và 2014 trang PDF
39. Không tuyên bố đã xem trực quan mọi trang PDF hoặc chứng nhận OCR toàn corpus.
Trang ở ledger là trang PDF canonical, không mặc định là số trang in.

## Nhóm lỗi đã sửa

- Nhãn làm đổi nghĩa: chuẩn B1 đầu ra bị gọi đầu vào; quyền xin nghỉ khi động
  viên bị gọi quyền được động viên; học phần nâng cao bị đổi thành chương trình
  nâng cao; lỗi cán bộ không lập biên bản bị gọi là lỗi chung của sinh viên.
- Mất điều kiện/chủ thể: bổ sung modality xin/xét, xác nhận y tế, điều kiện GPA
  cho giới hạn 18 tín chỉ; giữ cả giáo viên chủ nhiệm và cố vấn khi nguồn nói cả hai;
  làm rõ giảm giờ dạy **và hưởng** phụ cấp, không phải giảm phụ cấp.
- Scope: 8 trường cohort thực ra là năm học/học kỳ/trạng thái/cùng lớp chuyển
  sang condition; 3 trường program thực ra là học phần hoặc affiliation chuyển
  sang subject. Giữ nguyên quote nguồn, không đổi khóa tuyển sinh thật.
- 6 node là fragment chung chung hoặc legal basis/status bị gán nhầm scope được
  ngừng sử dụng; không xóa nội dung luật hoặc mapping nguồn tương ứng.
- Loại liên kết chỉ dùng tiêu đề, danh mục chương trình hoặc sự nhắc tới làm
  `REGULATES`/`DEFINED_IN`, và các applicability/target không được nguồn hỗ trợ.
  Giữ các bước quy trình/nội dung bắt buộc có governing provision rõ ràng.
- E213/E1248/E3038 là định nghĩa: chuyển về `DEFINED_IN` với hướng concept →
  provision; giữ các cạnh định nghĩa đúng sẵn có, không tạo bản trùng.

Quy tắc này áp dụng cả ba quy chế, không dựa vào case ID hay đáp án benchmark.
Theo ADR0013, `REGULATES` không phải liên kết chủ đề chung; Tree/family/mapping
vẫn cung cấp cấu trúc và ngữ cảnh cho các đoạn tiêu đề/danh mục bị loại cạnh.

## Những nghi vấn không được tự sửa luật

- 2010 Điều 33(1)(a): PDF thực sự ghi “đạt dưới điểm D”; giữ literal, không tự
  thay bằng ngưỡng suy đoán. N1996 không bị sửa.
- 2022 Điều 46(2): scan thực sự dẫn Điều 22 khi nói quy đổi điểm; E2791 giữ
  tham chiếu đó, không tự đổi sang Điều 38 dù có nghi vấn lỗi biên soạn nguồn.
- 2014 Điều 38(3)(a): PDF thực sự ghi “không có điểm”; không tự chèn số 0 theo
  quy chế khác. E3802 được giữ.
- Ba khác biệt biên tập Tree “Hạ bậc công tác” so với literal PDF “Hạ tầng công
  tác” ở 2010/2014/2022 vẫn được ghi cảnh báo theo T127; release này không sửa
  Tree hoặc tuyên bố mọi quote đã khớp nguyên văn PDF.
- E223/E1617 ban đầu bị nghi positive applicability ở ngoại lệ. Đọc lại contract
  và E3157 cho thấy `APPLIES_TO` nối toàn provision tới phạm vi ngoại lệ, không
  khẳng định mọi nghĩa vụ chính áp dụng dương tính; giữ cạnh và quote ngoại trừ.
  Nghi vấn được ghi là resolved concern, không xóa ngoại lệ đúng.

`UNRESOLVED=0` chỉ nói mọi record đã có disposition theo phạm vi review; không
có nghĩa các bất thường literal của chính nguồn hoặc mọi rủi ro pháp lý đã biến mất.

## Embedding và consumer

Giữ `AITeamVN/Vietnamese_Embedding`, revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, max length 2.048, dimension 1.024,
không prefix. Chạy local encoder đã pin, không gọi API. Re-embed đúng 28 entity
rows có text thay đổi; 726 family vectors và mọi entity row còn lại nguyên giá trị.
6 inactive entity rows vẫn giữ để replay nhưng không vào active entity catalog.
Manifest giữ timing của base build và đánh dấu riêng overlay, không giả đó là
timing build mới. Stored 3.664 entity rows; active 3.658 non-document entities.

Consumer verification: 1.513 own-source resolutions, 726 nonempty family groups,
3.658 active entity vector lookups và constructor thật của PaperStyleRetriever
đều đạt. 164 Hybrid article units khớp clean Tree v1.1; Hybrid index vẫn
`standard-v1-3`. Mapping 3.979 pairs, native/citation Tree 1.513 records không đổi.

## Kiểm thử và tái lập

43 tests tập trung kiểm coverage/hash/source/patch/retype/retirement, vector
overlay và atomic publication đạt. Lượt root đầu 2.927 PASS/3 fixture setup ERROR:
imported fixture không được expose khi collect toàn repo. Đã tách pure factory,
giữ nguyên assertions và chạy lại toàn bộ: **2.930 PASS, 1 warning Starlette sẵn có**.
Root sau activation chạy lại: **2.930 PASS/1 existing warning, 132,89 giây**.
Ruff ba packages PASS; mypy ba source packages **253 files PASS**.

```powershell
uv run --locked --offline edu-law-rag bookrag-verify
uv run --locked --offline ruff check packages/data_pipeline packages/rag_engine packages/eval_harness
uv run --locked --offline mypy packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src --python-version 3.12 --cache-dir tmp/t128-mypy
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/t128-recheck
```

Default loader sau activation: **1.513 tree / 1.475 provisions / 3.661 graph nodes /
2.540 semantic edges**. Chi tiết receipt và hashes tại
`data/reports/t128-full-graph-review-20261015/`:
`inventory.json`, `review-queue.json`, `source-packets.json`,
`full-review-ledger.json`, `corrected-audit.json`, `consumer-verification.json`,
`verification-seal.json`. Notes snapshot giữ `status: IN_PROGRESS` từ lúc mở
workstream; `reviewStatus: COMPLETE_PRIMARY_SOURCE_REVIEW`, manifest/ledger và
receipt cuối mới là trạng thái đóng, không sửa ngược snapshot đã publish.

Để tái tạo release vào **thư mục mới chưa tồn tại**, gọi API package
`publish_full_graph_review(root, parent_config, notes_path, destination)` trong
`retrieval/bookrag/full_release.py`, với `parent_config.bundle_path` là bundle
T127 và notes là `configs/data/bookrag-full-review-20261015-notes.json`.
Không dùng config active mới làm parent. Compiler/loader từ chối source hash sai;
publisher kiểm local vectors rồi atomic stage/validate/rename. Re-embedding trên
hardware khác không được bảo đảm byte-identical: release đã khóa mới là artifact
tái lập chính, phải sao lưu cả bundle và cache/model khi cần.

Worktree có nhiều thay đổi/untracked đã tồn tại; không stage/commit/push hoặc
claim Git HEAD đủ tái lập. Seal khóa file hiện hành của lát này; các raw artifacts
và bundle ignored cần sao lưu cùng workspace. `source/audit.json`/`source/review.json`
trong bundle là lịch sử import/T127 nguyên byte, không phải audit/count T128;
dùng `semanticReview`, full ledger và corrected receipt cho release mới.

## Giới hạn và bước sau

Release sửa lỗi dữ liệu đã tìm thấy, không hứa graph không còn bất kỳ lỗi nào.
Không chạy Qwen/DeepSeek/judge hoặc benchmark mới; chưa có bằng chứng retrieval,
answer accuracy hay Adaptive superiority tăng. Không thay prompt/router/guards,
hai nhánh RAG hoặc default experimental flags. T109/T116 quality và final
evaluation vẫn OPEN; T121B failed/OFF và scores cũ giữ nguyên. Phép đo sau phải
freeze bundle mới cho tất cả phương pháp dùng graph này, không trộn với scores cũ.

API đang chạy cần restart để nạp config. Rollback có chủ ý: đặt `bundlePath` về
parent T127 `data/indexes/bookrag-aiteamvn-2048-v1-reviewed-20261015`, chạy
`bookrag-verify` và restart API; không xóa release mới hoặc chỉnh manifest cũ.
