# Đóng băng hai baseline ngoài repo (F32, 14/11/2026)

Bổ sung cho [freeze-20261114](freeze-20261114.md). Manifest đó chỉ băm repo này. LightRAG và RAPTOR là bản clone từ repo
chính thức, đã sửa tại máy để chạy trên ba văn bản quy chế đào tạo. Trước 14/11 các sửa đổi đó còn chưa commit hoặc
untracked. User yêu cầu ngày 14/11/2026: commit tại máy, không push lên GitHub, rồi đóng băng.

Manifest đầy đủ: [freeze-20261114-baselines.json](freeze-20261114-baselines.json) (sha256 `b7531eb0…7fcb2`).

| Repo | Upstream (bản gốc) | Commit tại máy | Tag cục bộ | Còn untracked |
|---|---|---|---|---|
| `D:/LightRAG` | `aaebfe1bb` (HKUDS/LightRAG) | `b49cb5589` runner/chấm/test; `99ee67113` adapter capability-v1 | `freeze-20261114` → `99ee67113` | `tasks/`, `tmp/` (ghi chú, ảnh tạm) |
| `D:/raptor` | `7da1d48` (parthsarthi03/raptor) | `e5299fc` sửa cho corpus VNU; `f8960f9` adapter capability-v1 | `freeze-20261114` → `f8960f9` | `tasks/` (ghi chú) |

Commit do DangShark đứng tên, không push. Remote `origin` vẫn trỏ về repo gốc. File `.env` thật nằm trong ignore; file
`.env*.example` được commit với key để trống.

## Dữ liệu runtime (bị ignore, băm trong manifest)

| Repo | Đường dẫn | Số file | sha256 nhóm |
|---|---|---|---|
| LightRAG | `configs/edu_law_baseline_legal_qwen_thinking_24kb_v1.json` (fingerprint `b134d5eb…`) | 1 | `4bb5bae7…` |
| LightRAG | `configs/edu_law_baseline_legal_v1.json` (config đã seal) | 1 | `f6928b41…` |
| LightRAG | `data/edu_law_baseline/legal-structure-v1` (snapshot) | 16 | `57a7a5cb…` |
| LightRAG | `data/edu_law_baseline/model` (embedding, 2,29 GB) | 11 | `38e03cf1…` |
| LightRAG | `rag_storage/edu_law_baseline-legal-v1` (index) | 12 | `fe0fdbbe…` |
| LightRAG | `output/edu_law_baseline-legal-v1/index-seal.json` | 1 | `c5becc60…` |
| RAPTOR | `configs/vnu.yaml` | 1 | `5a05d816…` |
| RAPTOR | `data` (corpus, snapshot đánh giá) | 41 | `318c7826…` |
| RAPTOR | `artifacts/vnu-legal-v4` (cây; `tree.json` `f7d8f645…`) | 235 | `452740bb…` |

sha256 nhóm là sha256 của danh sách `đường_dẫn  sha256` đã sắp xếp; sha256 từng file nằm trong manifest JSON.

## Kiểm tra trước khi đóng băng (offline, 0 call)

- LightRAG:
  - `tests/evaluation`: 78 passed; ruff sạch.
  - Fingerprint config 24 KB là `b134d5eb…`, khớp F26.6.
  - `query_time_differences` so với config đã seal ra `[]`.
  - `verify_snapshot`, `verify_model`, `verify_legal`, `verify_seal` đều đạt sau commit.
  - Lúc truy vấn cache LLM đang tắt (`enable_llm_cache=False`), nên index không đổi khi chạy.
- RAPTOR:
  - `tests`: 37 passed. Biên nhận F26.5 ghi 41 là đếm sai: không file code/test nào sửa sau 13/11 10:21, và 33 hàm test
    cộng tham số hóa ra đúng 37.
  - `initialize_evaluator` không drift (1.513 node).
  - `tree.json` khớp `treeSha256` trong `tree-verification.json` (PASS).

## Quy tắc

- Không sửa code, config hay dữ liệu đã liệt kê cho tới khi chấm xong. Thư mục run mới nằm dưới `output/` (LightRAG) và
  `outputs/` (RAPTOR), không thuộc vùng đóng băng.
- Không `checkout` hay `reset` các file trên: `core.autocrlf=true` có thể đổi LF thành CRLF và làm lệch hash.
- Hai adapter ghi `codeRevision` dạng `lightrag@<HEAD>+edu-law-baseline-worktree` và `raptor@<HEAD>+vnu-baseline-worktree`.
  Từ nay `<HEAD>` là commit đã đóng băng ở bảng trên. Hậu tố `+…-worktree` là chuỗi cố định trong code, không có nghĩa là
  còn sửa đổi chưa commit.
- Thứ tự chạy giữ như [freeze-20261114](freeze-20261114.md): Adaptive → ép Hybrid → ép Hierarchical → LightRAG → RAPTOR.
