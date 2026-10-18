# T139 — Bỏ training/ACD và dọn workspace

16/10/2026. **COMPLETE_WITH_MANUAL_HANDOFF.** Không gọi LLM/network,
không stage/commit/push, không thay runtime hoặc kết quả T136/T138.

## Phạm vi đã loại bỏ

[ADR0097](../decisions/0097-remove-training-acd-scope.md) chốt **hủy hẳn**
fine-tune/SFT/QLoRA/Base–SFT và ACD, không còn trạng thái hoãn/làm sau.
Đã đồng bộ AGENTS, intent, main specification, plan, todo, README và layout.
Đã xóa các mục trainingT39–T44/T53/M1, model research question, module training
placeholder, experiment Base–SFT, acceptance và dependency tương ứng. T51 chỉ
còn fixed-context ablation cho RAG/prompt/pipeline, không phục vụ training.

Không có trainer hoặc ACD implementation/CLI/config đang dùng cần gỡ.
Schema `EvaluationSplit.SFT` và leakage regression vẫn đọc được dữ liệu lịch
sử; không thay schema/scorer để xóa một từ khóa. ADR, rubric/framework,
freeze, báo cáo và thesis lịch sử được bảo toàn; nội dung training cũ không
thể dùng làm backlog vì ADR0097 đã supersede phần phạm vi này.

## Dung lượng và thao tác

| Chỉ số | Kết quả |
|---|---:|
| Trước dọn, logical bytes đọc được | 22.240.256.897 (~20,71GiB) |
| Sau dọn, logical bytes đọc được | 11.712.818.819 (~10,91GiB) |
| Giảm thực đo trên cùng phạm vi | 10.527.438.078 (~9,80GiB) |
| Cache/pytest targets đã xóa | 502 |
| Targets bị chặn xóa và di chuyển | 46 |
| Cache bổ sung đã gom để user xóa | 2 (~86,07MiB, chưa tính là đã giải phóng) |

Số đo là **logical file lengths**, không phải biến động free-space vật lý.
Quét có48access failures nên không xác định kích thước đầy đủ các mục Windows
không cho đọc. Receipt không giả định mục không đọc được có kích thước0.

Inventory xác định548targets gồm Python/mypy/ruff/pytest cache và bản sao
fixture của các lượt pytest. Target phải nằm dưới workspace, không reparse
ancestor hoặc tracked file; không xóa root/tmp/data bằng wildcard rộng.
Các thư mục có raw case-results/sample/freeze/audit/seals không bị chọn chỉ
vì tên tmp. Kết quả âm và các source snapshot cần tái lập vẫn giữ.

Vòng1 xóa502targets;46targets bị chặn cả hai thao tác. Lệnh xóa bổ sung bị
môi trường từ chối trước thực thi; không đổi công cụ để vượt chặn. Đã dùng
Move-Item recoverable để gom `tmp/uv-cache` và `apps/web/.next/cache` về folder
manual theo quyền user. Hai testtmp T139 bổ sung đã ABSENT, không xóa lại.

## Phần giữ nguyên và kiểm chứng

Giữ corpus canonical/extraction support, gold300, schema, active Hybrid index,
T128 graph/tree/mapping, pinnedAITeamVN encoder, model reranker còn consumer
CLIgraph, venv/node_modules và source/uncommitted work. Khoảng4,26GiB modelcache
không phải Qwen local sinh câu trả lời; không xóa encoder/reranker cần cho
retrieval hoặc tái lập graph offline chỉ vì kích thước lớn.

- 14.395retained file hashes kiểm trước/sau đều khớp;875filecache đổi đường dẫn
  trong số đó đã kiểm hash ở nơi mới. Không coi authorized move là mất dữ liệu.
- BookRAG verify PASS:1513tree nodes,1475provisions,3661graph nodes,2540edges.
- 10focused tests sau dọn PASS, JUnit lưu ngoài basetemp. Không chạy live API,
  không train/re-embed hoặc sửa prompt/gates để xác minh cleanup.
- PowerShell parser PASS, stale-task/module scan không còn training milestone;
  git diff check không phát hiện whitespace error. Không xóa tracked source.

Đã thêm quy tắc AGENTS dọn basetemp/fixture sau verification, giữ JUnit/receipt
ngoài fixture; không áp dụng quy tắc đó cho kết quả thực nghiệm thật. Không
đánh đồng dọn cache hoặc technical PASS với cải thiện điểm Adaptive.

## Bàn giao xóa thủ công

Folder: [`_delete-manually-20261016`](../../_delete-manually-20261016/README.md).
Danh sách cuối có48entries tại
[`manual-delete-final.json`](../../_delete-manually-20261016/manual-delete-final.json):

- 2`MOVED_FOR_MANUAL_DELETE`: xóa theo `Destination` để giải phóng thêm khoảng86MiB.
- 46`BLOCKED_AT_ORIGINAL_PATH`: vẫn ở `Original`. Nếu có `PartialDestination`,
  đó là phần folder do move không hoàn tất; cả hai nơi đều thuộc target fixture.

Không đổi ACL/chiếm quyền sở hữu hoặc kill process. User có thể tự xử lý quyền
và xóa các target cụ thể; không suy danh sách này là quyền xóa toàn bộ tmp/data.
Cache/fixture đã xóa không vào Recycle Bin, có thể tạo lại bằng test/build;
không phải dữ liệu nghiệp vụ đã được sao lưu để khôi phục nguyên byte.

## Hồ sơ

- [Inventory/protected hashes](../../tmp/t139/cleanup-manifest.json).
- [502deleted/46blocked receipts](../../tmp/t139/cleanup-results.json),
  [vòng1 summary](../../tmp/t139/cleanup-summary.json).
- [Supplement receipts](../../tmp/t139/supplement-results.json),
  [final verification](../../tmp/t139/final-verification.json),
  [JUnit](../../tmp/t139/post-cleanup-tests.xml).
- Maintenance utility: `scripts/maintenance/cleanup-workspace-20261016.ps1`.
  Đây là đợt đã chạy, không rerun để xóa lại targets hoặc thay receipt cũ.

T139 hoàn tất theo acceptance có manual handoff. Adaptive vẫn cần cải thiện
chất lượng theo bằng chứng T136/T138; T137 vẫn blocked. Không mở thí nghiệm
mới trong công việc cleanup này.
