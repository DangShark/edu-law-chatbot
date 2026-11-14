# Receipt: dọn repo trước đóng băng (F27, 13/11/2026)

Người dùng duyệt danh sách ngày 13/11/2026. Mục tiêu: nhánh `main` chỉ còn bản hoàn thiện; lịch sử phát triển được
ẩn, không mất. Không sửa dòng nào trong vùng code chạy thật của hệ thống đóng băng.

## Giữ lịch sử

- Bốn commit gom mọi thay đổi còn chờ trước khi dọn (`d102bb3`, `c4c2655`, `d23cd13`, `1ce92c5`), tag
  `dev-history-20261113` trên `1ce92c5`.
- Kho ngoài repo `D:/archive-KLTN/edu-law-chatbot-dev-20261113/` có manifest `SHA256SUMS.tsv`:
  - `edu-law-chatbot-dev-history-20261113.bundle`: git bundle mọi ref;
  - `repo-removed/`: bản sao từng file gỡ khỏi Git, giữ đường dẫn tương đối, cùng bản đầy đủ của các README/tài liệu
    viết lại (`*-full-20261113.md`);
  - `tmp/`: 130 mục cũ của `tmp/` (receipt, log và script của các lượt đo T110–T168);
  - `output/pdf/`: bản `.tex`/PDF cũ.

## Gỡ khỏi Git (vẫn có trong tag)

| Nhóm | Số file | Nội dung |
|---|---|---|
| Code | 56 | 50 module `eval_harness` (harness T140–T167, chuỗi dựng benchmark v2.x, `benchmark_final`, module không entrypoint nào import), 5 module `rag_engine`, 1 module `data_pipeline` |
| Test | 52 | Test riêng của các module trên; 403 test case |
| ADR | 99 | Giữ 22 ADR còn hiệu lực, mục lục ở `docs/decisions/README.md` |
| Tài liệu khác | 212 | `docs/operations` (143), `docs/evaluation` (35), spec trung gian (20), `docs/archive` (9), `docs/ideas`, `docs/status` cũ, `CHANGELOG.md`, `scripts/` (2) |
| Dữ liệu | 25 | Bộ v2 → v2.3 cùng manifest/split, `v2-authoring/`, `t161-version-checks-v1.json`, `final-benchmark-v1.commitment.json`, `development-v1-1.manifest.json`, `edu-law-evaluation-framework-v1.md` |
| Config | 6 | Config không code/test/config nào nhắc tới |
| File agent | 3 | `AGENTS.md`, `apps/web/AGENTS.md`, `apps/web/CLAUDE.md`: bỏ khỏi Git, giữ bản local, thêm vào `.gitignore` cùng `.claude/`, `.Codex/` |

`data/benchmarks/edu-law-benchmark-v2.4-200.json` (chưa từng commit) đã xóa theo quyết định của user.

Cách chọn code: đồ thị import tĩnh từ `apps/api/main.py`, `edu_law_api`, CLI `edu-law`/`edu-law-rag`/`edu-law-eval`,
`edu_law_eval.capability` và mọi test giữ lại; chỉ gỡ file không nằm trong đồ thị đó. `eval_harness/cli.py` bỏ các lệnh
`benchmark-v2-*` và `benchmark-final-*`.

## Giữ lại có lý do

- `legacy_workflow/`, `legacy_retrieval/`, `workflow/evidence_focus.py`: test lõi của `rag_engine` còn import.
- `apps/api/development_smoke.py` và `workflow/development_smoke*.py`: test `query_api` nạp theo đường dẫn file.
- `output/archives/`: dữ liệu cũ mà test đọc qua `legacy_paths`.
- `docs/operations/t164-icl-examples-approved-20261026.txt` (runtime đọc khi bật ICL),
  `docs/operations/t160-article-pairs-20261022.csv` (CLI Graph v2 đọc), `docs/status/r2-*-review.md` (test kiểm hash).
- `data/benchmarks/development-v1.*`, `gold-pilot-*`, `archive/v1/`: test còn đọc.
- Thư mục dữ liệu sinh cục bộ trong `data/`: không đụng tới.

Các link markdown trỏ tới file đã gỡ (131 link) được đổi thành chữ thường, không đổi nội dung.

## Kiểm chứng

| Kiểm tra | Trước | Sau |
|---|---|---|
| sha256 vùng đóng băng (246 module trong đồ thị import của API, CLI, bộ chấm + `configs/`) | 296 file | 290 file, 0 file đổi, 0 file code mất; 6 file mất là 6 config đã gỡ |
| `pytest` (4 package) | 3.465 passed | 3.062 passed; 403 case mất đều thuộc 52 file test đã gỡ, 0 case mới |
| `ruff check packages apps/api` | sạch | sạch |
| `mypy` | 319 file sạch | 263 file sạch |
| Web `vitest`, `tsc --noEmit`, `eslint` | | 18 passed, sạch, sạch |

Hash trước/sau và JUnit nằm ở `tmp/f27/` (từ 14/11/2026 chuyển sang `D:/archive-KLTN/edu-law-chatbot-dev-20261114/tmp/f27/`, xem [F30](repo-cleanup-20261114.md)). Lượt chạy đầu sau khi gỡ có 66 test fail, do đã chuyển nhầm `output/archives/`
và gỡ nhầm `apps/api/development_smoke.py`; cả hai đã được trả về trước lượt kiểm chứng cuối.

## Còn lại

- Ba thư mục basetemp rỗng `tmp/pytest-retrieval-lab-*` và `.pytest_tmp`, `.pytest_cache` bị khóa quyền (ACL), cần
  xóa tay bằng quyền admin.
- Manifest có các dòng `ERROR` cho symlink `current` trong các basetemp pytest cũ thuộc `tmp/` (không phải dữ liệu).

## Quay về

- File đã gỡ: `git checkout dev-history-20261113 -- <đường dẫn>`, hoặc chép từ `repo-removed/`.
- Dữ liệu cục bộ: chép từ kho ngoài về đúng đường dẫn cũ, đối chiếu `SHA256SUMS.tsv`.
