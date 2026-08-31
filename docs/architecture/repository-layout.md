# Quy chuẩn tổ chức repository

Tài liệu này mô tả nơi một file **đang dùng** phải được đặt. Cấu trúc đầy đủ của
hệ thống tương lai nằm trong Specification; không tạo trước các thư mục rỗng chỉ
để giống sơ đồ đích.

## Nguyên tắc

1. Tổ chức theo capability/package, không theo loại file chung chung.
2. Business logic có API rõ ràng nằm trong package; CLI và app chỉ wiring.
3. Test đi cùng package sở hữu hành vi đó.
4. Dữ liệu nguồn, dữ liệu dẫn xuất, cache và model artifact có vòng đời khác
   nhau nên không trộn chung.
5. Một khái niệm chỉ có một implementation đang hoạt động. Mã cũ đã được package
   thay thế phải xóa, không để hai pipeline song song.

## Cấu trúc hiện tại

```text
edu-law-chatbot/
├── configs/
│   ├── data/                       # allowlist/cấu hình pipeline dữ liệu
│   ├── evaluation/                 # rubric/config development evaluation
│   ├── retrieval/                  # cấu hình retrieval đã khóa
│   └── graph/                      # cấu hình extraction/build entity graph
├── data/
│   ├── main_data/
│   │   ├── canonical/              # ba nguồn canonical bất biến
│   │   └── extraction_support/     # representation hỗ trợ, không tăng corpus
│   ├── interim_markdown/           # output dẫn xuất, local/ignored
│   ├── processed/                  # clean Tree, Graph, mapping đã publish
│   ├── graph_extraction/           # candidate/review/provenance và _archive
│   ├── reports/                    # quality/pilot/visualization và _archive
│   └── indexes/                    # vector index/manifest dẫn xuất, local/ignored
├── docs/
│   ├── architecture/               # quy chuẩn và sơ đồ kiến trúc
│   ├── decisions/                  # ADR đã chấp thuận
│   ├── ideas/                      # giả thuyết nghiên cứu
│   ├── intent/                     # mục tiêu và phạm vi
│   ├── specs/                      # yêu cầu/contract đích
│   └── status/                     # snapshot triển khai có thể thay đổi
├── packages/
│   ├── data_pipeline/
│   │   ├── src/edu_law_data/       # implementation
│   │   └── tests/                  # unit/integration test của package
│   ├── rag_engine/
│   │   ├── src/edu_law_rag/
│   │   │   ├── providers/          # adapter LLM/provider, không chứa graph policy
│   │   │   ├── retrieval/          # contract, source, ranking, Standard/Hierarchical
│   │   │   ├── graph/              # entity, relation, review, publication, quality
│   │   │   └── cli/                # main và đăng ký command theo capability
│   │   └── tests/                  # phản chiếu providers/retrieval/graph/cli
│   └── eval_harness/
│       ├── src/edu_law_eval/       # evaluation schema và leakage validation
│       └── tests/                  # schema/dataset tests
├── references/
│   └── papers/                     # bài báo tham khảo local, PDF không track Git
├── tasks/                          # plan và backlog
├── AGENTS.md
├── README.md
└── pyproject.toml
```

## Quy tắc đặt file

| File hoặc hành vi | Vị trí sở hữu |
| --- | --- |
| Inventory, routing, extraction PDF/Markdown, VLM batch | `packages/data_pipeline/` |
| Normalization, segmentation, Tree validator, Qwen audit/review-assistance workflow và clean publisher | `packages/data_pipeline/` |
| Allowlist và tham số pipeline dữ liệu | `configs/data/` |
| Tài liệu gốc đã khóa | `data/main_data/` |
| Markdown, ảnh render, candidate chưa duyệt, audit manifest/report, review suggestions và human review | `data/interim_markdown/` |
| Clean Tree/clean graph/mapping/manifest đã qua gate; isolate/ownership/selective-cleanup publication, quality, unresolved và topology/HTML nhiều lớp | `data/processed/`, `data/reports/` |
| Standard/Hierarchical RAG config, R2 lock, index và report | `configs/retrieval/`, `data/indexes/`, `data/reports/` |
| Provider adapter | `packages/rag_engine/src/edu_law_rag/providers/` |
| Retrieval contract, ranking, source resolver, Standard và Hierarchical RAG | `packages/rag_engine/src/edu_law_rag/retrieval/` |
| Entity/relation extraction, review, publication, mapping, quality và trực quan hóa | `packages/rag_engine/src/edu_law_rag/graph/` |
| CLI wiring theo capability; không đặt business logic ở đây | `packages/rag_engine/src/edu_law_rag/cli/` |
| Config, checkpoint, candidate/proposal/final review, canonical entity set và redirect của graph | `configs/graph/`, `data/graph_extraction/` |
| Development evaluation, paired pilot, v4–v4.1 comparison và R2 lock verification | `packages/eval_harness/` |
| Quyết định kiến trúc đã chấp thuận | `docs/decisions/` |
| Trạng thái và bước tiếp theo | `docs/status/current.md`, `tasks/` |
| Bài báo dùng cho tổng quan nghiên cứu | `references/papers/` |

Không tạo `helpers.py`, `common.py` hay `utils.py` để gom hành vi không liên
quan. Tên module phải diễn đạt capability như `routing.py`, `inventory.py` hoặc
`citation_verifier.py`.

## Module tương lai

Các capability sau vẫn thuộc thiết kế nhưng chưa có implementation:

- `packages/rag_engine/`: đã có retrieval contract; Standard RAG, Legal
  Tree–Graph, adaptive workflow và citation verification được bổ sung theo task.
- `packages/eval_harness/`: đã có evaluation contract, leakage validator và
  development dataset loader; metrics/experiment runner bổ sung theo task.
- `packages/sft_training/`: chuẩn bị dữ liệu và QLoRA Qwen 2B/4B/9B.
- `apps/api/` và `apps/web/`: chỉ tạo sau khi workflow core ổn định.
- `docker/`: chỉ tạo khi có service thực cần môi trường chạy tái lập.

Mỗi thư mục được tạo cùng task đầu tiên sở hữu code/test thật; README placeholder
không phải implementation.

## Kết quả hợp nhất pipeline cũ

Trong đợt dọn 2026-08-17, không có logic in-scope nào cần giữ trong `scripts/`:

| Script cũ | Nơi thay thế hoặc quyết định |
| --- | --- |
| Router/render PDF | `edu_law_data.routing` và `edu_law_data.pipeline` |
| Qwen-VL extraction | `edu_law_data.vlm` và `edu_law_data.vlm_batch` |
| Ghép/sanitize Markdown | `edu_law_data.markdown` và pipeline có provenance |
| DOC→DOCX, quét tự do `data/raw` | Loại bỏ vì ghi cạnh nguồn hoặc vượt allowlist |
| Tạo/validate schema `data/final` cũ | Loại bỏ; clean-data schema mới thuộc T05–T12 |

Do CLI `edu-law data` đã gọi trực tiếp package, toàn bộ script cũ được xóa để
tránh hai implementation có hành vi khác nhau.

## Vòng đời file và chính sách dọn

| Nhóm | Ví dụ | Chính sách |
| --- | --- | --- |
| Nguồn | `data/main_data/` | Giữ, bất biến, track Git |
| Kết quả đang dùng | `data/interim_markdown/` | Giữ local; chỉ tái tạo khi pipeline đã kiểm chứng |
| Artifact Tree–Graph đang khóa | `clean-tree.json`, Graph/Mapping/Redirect v4.1, R2 lock | Giữ nguyên đường dẫn và hash; không dọn như cache |
| Mốc so sánh | Graph/Mapping/manifest/report v1, v2, v3, v4-final | Giữ để đánh giá khóa luận |
| Lịch sử không còn consumer | `data/**/_archive/` | Giữ kèm inventory/hash; không dùng làm input runtime |
| Code/config/docs/test | `packages/`, `configs/`, `docs/`, `tasks/` | Track Git và review |
| Cache/build metadata | `__pycache__/`, `.pytest_cache/`, `*.egg-info/` | Xóa tự do, không track |
| Tạm thời | `tmp/`, ảnh review sinh lại được | Xóa sau khi kiểm tra, không track |
| Model/run artifact | checkpoint, adapter, log huấn luyện | Lưu ngoài Git, chỉ track manifest/hash |
| Bài báo PDF | `references/papers/*.pdf` | Giữ local/Zotero; chỉ track danh mục |

## Dependency mong muốn

`apps` được phép phụ thuộc vào public contract của `packages`; package không
được import ngược từ app. `rag_engine` có thể dùng clean-data contract nhưng
không được ghi vào nguồn. Evaluation và training gọi API công khai của package,
không copy implementation riêng.
