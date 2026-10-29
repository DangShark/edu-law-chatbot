# Dọn workspace T165B (28/10/2026)

Quyết định user 27–28/10: baseline cuối không còn BookRAG chính thức T158; bỏ hẳn Modal/Colab; luận văn chỉ dùng kết quả
T140 trở đi; bỏ Graph v5 (gradient ER); `data/` chỉ giữ thứ đang dùng (Tree v1-2, benchmark v2.3 và các release liệt kê
trong [data/README](../../data/README.md)), phần còn lại chuyển sang `D:\archive-KLTN`. Tiếp nối
[T165A](workspace-cleanup-20261027.md). Không stage/commit.

## Cách chọn

- **Eval:** dựng đồ thị import (AST, gồm import trong hàm và tên module trong chuỗi) từ 42 harness T140–T164 và
  benchmark v2. 60 module nằm ngoài phần các harness này cần và chỉ có `cli.py`/test của chính chúng dùng → gỡ.
  Giữ `paired_statistics` (bootstrap dùng được cho luận văn), `pilot`/`hierarchical_pilot`/`retrieval` (trước T82) và
  `legacy_*` (khoảng 90 test lõi rag_engine dùng). Test được gỡ theo đúng module nó kiểm.
- **Data:** giữ nếu (a) user liệt kê, (b) code/test còn giữ đọc, hoặc (c) là provenance của release đang dùng.
  Kiểm bằng grep đường dẫn trong `src`, `tests`, `configs`, script `tmp/t16x`, rồi chạy full suite.

## Code đã gỡ

| Cụm | Nội dung |
| --- | --- |
| Eval T82–T139 + T158 | 60 module, 61 file test, 16 lệnh `edu-law-eval` (danh sách ở [README eval](../../packages/eval_harness/README.md)) |
| Graph v5 | 22 module (`graph/entities/gradient_*`, `graph/publication/gradient_*`, `cli/gradient_commands.py`), 17 file test, 4 config v5; nhánh v5 trong `graph/quality/audit.py`, `visualization.py`; 2 test v5 trong `test_isolate_audit.py`, 1 trong `test_visualization.py` |
| Host Modal | `apps/modal_qwen`, `apps/modal_reranker`, `serving/`, `reranking/{host,windows,classifier}.py`, `tests/serving/`, `configs/llm/modal-requirements.txt`; `retrieval_comparison` thôi hash `apps/modal_qwen/main.py` |
| Dependency | extra `graph-v5`, `bookrag-official`; `uv.lock` bỏ beautifulsoup4, json-repair, sentencepiece, soupsieve, tiktoken (`uv lock --offline`) |
| `pyproject` | bảng `[tool.edu-law.verification]` bỏ 68 mục trỏ test/lệnh/script đã gỡ, cắt đường dẫn đã xóa ở 7 mục |

Provider mặc định khi không đặt `WORKFLOW_LLM_PROVIDER` đổi từ `QWEN_REMOTE` sang `EMPIRIOLABS`; test mới
`test_default_query_provider_is_empiriolabs_with_deep_thinking`. Tám test của đường `QWEN_REMOTE` từng dựa vào mặc
định cũ được ghi provider tường minh (không đổi assertion). Client `QWEN_REMOTE` (`providers/remote.py`,
`modal_redirect.py`) và reranker `VIETNAMESE_REMOTE` (`retrieval/cross_encoder.py`, `reranking/contracts.py`,
`cross-encoder-saved`) **còn lại**: khoảng 30 test workflow dùng `RemoteChatClient` làm provider; gỡ cần viết lại các test
đó → chờ user quyết định.

Sửa test ghi vào `tmp/` của repo: `test_coverage_calibration.py` (ghi `tmp/t103`) đã gỡ cùng module T103;
`rag_engine/tests/cli/test_role_smoke.py` ghi `tmp/t110/test-role-<uuid>.json` mỗi lần chạy (417 file tích tụ) → fixture
`receipt` ghi vào `tmp/pytest-role-smoke/` rồi tự xóa; assertion giữ nguyên. Hai helper test tách sang
`eval_harness/tests/saved_context_fixture.py` cho `test_saved_cross_encoder.py`.

## Dữ liệu chuyển sang `D:\archive-KLTN\data\` (511 MB, 8.460 file)

36 mục, giữ đường dẫn tương đối: Graph v5 (`processed/*-v5*` 6 file, `graph_extraction/bookrag-v5`, `reports/bookrag-v5`,
report/pilot v5), `graph_extraction/_archive`, `indexes/` bản nháp 25/10 (`concept-aliases`, `concept-cards`,
`gt-link-repair`), `concept-equivalence-v2`/`v2-verified`/`v4`, `legal-rule-graph-v3-20261024`,
`bookrag-aiteamvn-2048-v1-reviewed-20261015` (T127), `standard-v1-2` index, pilot v4.2, `workflow-route-dev-v1.json`,
`gold-pilot-20-candidates-qc-v1.md`, `reports/t127-*`, `reports/t133-*`. Danh sách: `D:\archive-KLTN\data-moved-20261028.list.txt`;
sha256 từng file: `D:\archive-KLTN\data-moved-20261028.sha256` — đã kiểm lại tại nơi mới, 8.460/8.460 khớp.
Token DPAPI Modal cũ ở `D:\archive-KLTN\apps-modal_qwen-credentials\` (không xóa secret, không đọc nội dung).

Giữ lại dù không phải pointer runtime: `concept-cards-v1-20261026` (`tree-rebase` liệt kê là release đang phục vụ),
`concept-equivalence-v1-20261026` (profile Q4 của `t164_q4_answers`), `bookrag-aiteamvn-2048-v1` và
`-v1-full-reviewed-20261015` (`test_question_bound_own_resolver`, `test_article_merge`), `-v2-aligned-20261017` và
`legal-rule-graph-v1-20261018` (harness T143–T161, `test_t161_graph_gate`), `standard-v1`/`-v1-3`, `clean-tree-v1-1`
(dựng benchmark v2), Graph v4.2 và `graph_extraction` v1–v6 (pipeline v4 và test), report T128/T143/T150/T161/T163/T164.
`configs/retrieval/standard-v1-1.yaml` (trỏ index không tồn tại) đã xóa; `standard-v1-2.yaml` khôi phục vì
`hierarchical-v4-2*.yaml` dùng. Hai test khóa layout (`test_artifact_layout`, `test_report_layout`) cập nhật danh sách theo
layout mới; `test_report_layout` vốn đã fail ở mốc trước khi dọn.

## `tmp/` T109–T139

`c2 consolidation t109* t110 t111 t113* t115 t116 t117 t118 t121a t121b t129 t130* t131 t132c t134 t135 t136 t138 t139`:
1.402 file → `output/archives/tmp-history-t109-t139-20261028.tar.gz` (181 MB, sha256
`212aa874e6f4ff4e18dc6f7f3b81b24749f51bc27981554dd551e3825fb1ada9`), manifest `.sha256.tsv` cùng tên. Giải nén thử:
1.402/1.402 hash khớp, danh sách trùng. Loại khỏi archive: 35 basetemp `pytest-*`/`pilot005-*` khóa ACL và 417 receipt
rác `t110/test-role-*.json`. `tmp/` 3,7 → 2,7 GB. Còn lại các thư mục rỗng khóa ACL trong `tmp/t110 t111 t113 t115 t138`
và `tmp/pytest-retrieval-lab-*`, `tmp/retrieval-lab-stage`, `.pytest_tmp` — cần quyền admin. Giữ `tmp/t158` vì
`t159_version_leakage` đọc kết quả đã lưu của T158.

## Verification

- Trước khi dọn: 3.873 passed, 3 failed, 20 errors (`answer_led_*`, `question_bound_protocol`, `test_report_layout`).
- Sau khi dọn: `uv run --offline --no-sync pytest -q -p no:cacheprovider --basetemp=tmp/pytest-t165` → **3.013 passed,
  0 failed** (log `tmp/t165/after-data.log`); `ruff check packages` sạch; `mypy` strict 285 file sạch;
  `edu-law data|edu-law-rag|edu-law-eval --help` chạy; `uv lock --offline --check` khớp.
- Khôi phục code: `git checkout -- <path>` (chưa commit). Dữ liệu: chép từ `D:\archive-KLTN\data\` về đúng đường dẫn;
  `tmp/`: `cd tmp && tar -xzf ../output/archives/tmp-history-t109-t139-20261028.tar.gz`.
