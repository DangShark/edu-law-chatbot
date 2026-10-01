# Kế hoạch tích hợp BookRAG vào Edu-Law — AITeamVN 2.048

Ngày chốt: 01/10/2026. Trạng thái: tích hợp runtime hoàn tất; M9 nghiên cứu bổ sung còn mở.
Quyết định mới thay phương án giữ BookRAG 512 token trong bản kế hoạch trước.
2.048 là giới hạn token đầu vào của embedding cho mỗi text; context retrieval vẫn
giới hạn 36.000 byte UTF-8, không phải context 2.048 token của LLM.

## Phạm vi đã duyệt

- Import nguyên bộ `candidate-leaf-explicit-exception-v3` của full corpus ba quy chế,
  cùng native tree, legal records, mapping và crosswalk. Không sinh lại graph.
- Grounded query dùng một luồng BookRAG-style + AITeamVN; bỏ binding Hybrid/v4.2
  và BOTH khỏi runtime. Giữ Clarification, document/cohort scope, generator,
  Citation Verifier, GENERAL_LLM và thí nghiệm QLoRA đã định nghĩa.
- Planner riêng dùng DeepSeek-V4-Flash của FPT. Generator/verifier giữ API DeepSeek
  hiện hành của Edu-Law. Không sao chép hoặc ghi credential vào artifact.
- Dùng AITeamVN revision `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, 1.024 chiều,
  L2-normalized, không prefix, max sequence length 2.048 cho vector và query.
- Giữ nguyên các thay đổi chưa commit, nguồn canonical và kết quả nghiên cứu cũ.

## Các lát cắt và acceptance

| Bước | Công việc | Điều kiện kiểm chứng |
| --- | --- | --- |
| M1 | ADR-0042, intent/spec và schema import | APPLICABILITY_SCOPE/EXCEPTION_TO giữ đúng nghĩa; không giả semantic review |
| M2 | Bundle tự chứa, hash/provenance | 1.513 node khớp local tree; citation 3626 về scan canonical; không dùng pickle |
| M3 | Vector AITeamVN 2.048 và model local | 726 family, 3.664 entity; 1.024 chiều; không chứa query benchmark |
| M4 | Planner và query encoder online | Câu chưa cache chạy được; một plan/request; lỗi schema sửa tối đa một lần |
| M5 | Port operators và matched diagnostic | Final visible context khớp nguồn; đo lại 69 câu với embedding 2.048 |
| M6 | Evidence/citation adapter | Node/text/trang không mất; coveredNodeIds chỉ gồm nội dung thực sự thấy |
| M7 | Một runtime grounded | Không Hybrid/v4.2/BOTH; không chọn lại 4/12 evidence; repair dùng cùng context |
| M8 | Tests, lint, type, live smoke/API | Unit test không gọi mạng; smoke thật có báo cáo riêng |
| M9 | Đánh giá held-out mới | Cần nhãn do người thực hiện duyệt; không lấy lại 69 câu làm held-out |
| M10 | Runtime mặc định và vận hành | Người thực hiện đã cho phép dùng luồng mới; lưu hướng dẫn phục hồi |

M9 là đánh giá nghiên cứu bổ sung, chưa được coi hoàn tất hoặc tự gán human review.
Người thực hiện đã cho phép thay runtime trong lượt này; không đặt thêm một vòng
xin duyệt code/default ngoài phạm vi đã chốt.

M1–M8 và M10 đã kiểm chứng: full regression 633 passed, focused cuối 22 passed,
Ruff PASS, strict mypy 129 source files PASS, API health READY, 2 live answers
qua verifier, 7/7 citation mở đúng nguồn. Rollback import/bindings dry-run PASS
trong sandbox; không rollback runtime hiện hành.

## Bundle và ranh giới code

- Active config: `configs/retrieval/bookrag-v1.yaml`.
- Bundle: `data/indexes/bookrag-aiteamvn-2048-v1/`, gồm `source/graph.json`,
  `source/mapping.json`, `source/trees/`, `source/crosswalk.json`, `citation-tree.json`,
  `vectors.npz`, `manifest.json`. Graph/mapping giữ nguyên byte/hash nguồn.
- Model local: `data/model_cache/bookrag-aiteamvn-dea33aa1/`, có manifest hash.
- Business logic: `edu_law_rag.retrieval.bookrag`; CLI chỉ gọi API package.
- Các thuật toán Hybrid/v4.2 và adapter tái lập lịch sử nằm trong
  `edu_law_eval.legacy_retrieval` / `legacy_workflow`, không thuộc runtime và
  không được dùng làm fallback. Artifact v4.2 được bảo toàn cho đối chiếu.
- Release manifest ghi authorization sử dụng; review_status của node/cạnh giữ
  nguyên UNREVIEWED/AUTOMATIC_UNREVIEWED, không đổi thành human-reviewed.

## Kết quả đã đo trong migration

| Cấu hình | Complete / 69 | Quote recall |
| --- | ---: | ---: |
| v4.2, context 18 KB | 40 | 73,6836% |
| v4.2, context 36 KB | 49 | 81,7719% |
| v2.1, context 36 KB | 51 | 84,2248% |
| BookRAG-style + AITeamVN 512 | 57 | 89,5963% |
| BookRAG-style + AITeamVN 2.048 | 57 | 89,6768% |
| Bản Edu-Law có workflow document scope, plan/vector cố định | 59 | 91,2871% |

69 câu là development candidates đã dùng nhiều lần, không phải gold human-reviewed
hay chứng cứ khả năng tổng quát hóa. Arm có scope kiểm tra đúng chính sách nguồn
của workflow; không đồng nhất với phép đo không nhận context người dùng.
Final visible context của port không thêm scope khớp 69/69; thứ tự candidate khớp
68/69, một câu khác thứ tự candidate không được chọn do sai số số thực PPR.

## Verification

```powershell
uv run edu-law-rag bookrag-verify
uv run pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/bookrag-integration-tests
uv run ruff check packages/rag_engine packages/eval_harness packages/query_api apps/api
uv run mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Mypy dùng target 3.12 theo Python 3.12.11 hiện cài; cấu hình cũ target 3.11 gặp
syntax trong stub NumPy hiện cài. Không tắt strict, thêm ignore hay giảm quality bar.
Báo cáo chi tiết: `docs/operations/bookrag-integration-20261001.md` và
`tmp/bookrag-integration-20261001/` (parity, live smoke, snapshot trước migration).
