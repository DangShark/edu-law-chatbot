# Receipt: dọn repo sau F28/F29, trước commit và đóng băng (F30, 14/11/2026)

Người dùng duyệt ngày 14/11/2026:
- mã thí nghiệm F28/F29 không chạy trong bản phục vụ được chuyển ra tag lịch sử;
- biên nhận trong `tmp/` được lưu ra ngoài repo.

Vẫn theo nguyên tắc của [F27](repo-cleanup-20261113.md): `main` chỉ giữ bản hoàn thiện, lịch sử được ẩn chứ không mất.

## Giữ lịch sử

- Tag `dev-history-20261114` trỏ tới commit `a14a310`, cha là `1ce92c5`. Commit này chụp nguyên cây làm việc trước khi dọn,
  gồm thay đổi F27 chưa commit cùng toàn bộ F28 và F29; không gồm `tasks/` và `references/`.
- Commit được dựng bằng index tạm, nên index và nhánh của người dùng không đổi. Tag chưa push.
- Kho ngoài repo `D:/archive-KLTN/edu-law-chatbot-dev-20261114/`, manifest `SHA256SUMS.tsv` gồm 189 file, 35,96 MB:
  - `edu-law-chatbot-dev-history-20261114.bundle`: git bundle của tag, sha256 `a2969492…48d2`;
  - `tmp/`: biên nhận `f26-judge-smoke`, `f27`, `f28`, `f28-live-smoke`, `f28-live-smoke-3b`, `f29`, cùng các file
    `f30-*` (hash trước/sau, JUnit, log).

  Mọi file đã đối chiếu sha256 với bản gốc trước khi xóa khỏi `tmp/`, không lệch file nào.

## Gỡ khỏi `main` (vẫn có trong tag)

| Nhóm | Nội dung |
|---|---|
| Router | `RouterProfile.V10_2`, `V10_2B`: prompt, cách quyết nhánh, schema; `RouterHeading` và danh sách tiêu đề Điều; trường trace `decisiveArticleShown`, `neededBeyondContext`. Lối đo của engine: `router_view(exclude)`, `router_article_pool`, `route_with_view` |
| Phạm vi văn bản | Profile `QWEN_V1`, `QWEN_ALWAYS_V1`; prompt `HELPER_V1`, `FULL_V2`; chế độ chỉ gọi Qwen khi regex còn dấu hiệu chưa rõ; `mentioned_documents` |
| Công cụ đo | `edu_law_eval.scope_probe`, `router_reach`, `router_counterfactual`; lệnh CLI `scope-probe`, `scope-probe-qwen-only`, `router-reach`; test của chúng |
| Dữ liệu | `data/benchmarks/scope-probe-v1…v4.json` |
| Test | `test_router_v10_2.py`, `test_router_article_pool.py`, cùng các test của biến thể đã gỡ trong `test_scope_extraction.py`. Test chặn lỗi F29.B (router mất thinking) chuyển sang `test_router_v10_1.py` |

## Kiểm tra

- Bản phục vụ không đổi:
  - sha256 của prompt và schema bước phạm vi (`FULL_V1`), cũng như của prompt và schema router (V10.1/V10.1A), trùng trước
    và sau khi gỡ (`tmp/f30-before-hashes.txt` và `tmp/f30-after-hashes.txt`, đã lưu trữ);
  - profile phục vụ vẫn là `QWEN_ALWAYS_V2` và `V10_1A`.
- Đường quay về vẫn còn: phạm vi `OFF`, router `V10_1` (và V7).
- Toàn bộ 3.126 test pass (F29 có 3.170; phần chênh là test của mã đã gỡ). Ruff và mypy (264 file) sạch.
- Hash vùng runtime: 191 file, `77196d5b…d012` (`tmp/f28/runtime-hash-f30.json`, đã lưu trữ).

## Còn lại

- Ba thư mục rỗng `tmp/pytest-retrieval-lab-*` bị khóa ACL; cần xóa bằng quyền admin.
- Commit và push `main`, push các tag: chờ người dùng.
