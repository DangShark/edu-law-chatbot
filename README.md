# Edu-Law Chatbot

T99 Vietnamese reranker: [plan](tasks/vietnamese-reranker-improvement-plan.md),
[kết quả và nguyên nhân](docs/operations/vietnamese-reranker-20261007.md).
Saved experiment âm; giữ default DISABLED, không thay Adaptive router.

## Runtime Adaptive hiện hành (15/10/2026)

T134 kiểm nguyênANSWER_LED_V1 đãđóng **QUALITY_FAIL/KEEP_OFF**; runtime vẫn
LEGACY,khôngpromote candidate. [Kết quả và giới hạn](docs/operations/t134-answer-led-recheck-20261015.md).
Các snapshot/proposal cũ không phải trạng thái đang phục vụ.

Query-time dùng **Qwen3.5-4B qua EmpirioLabs** cho router/planner/generation/
verifier/repair; chọn rõ `WORKFLOW_LLM_PROVIDER=EMPIRIOLABS` theo
[hướng dẫn hiện hành](docs/operations/empiriolabs-query-time.md). DeepSeek chính
thức giữ cho xây dữ liệu và judge offline, không là fallback query-time.
API/web/retrieval vẫn local. Modal đóng băng, Colab host đã gỡ; các báo cáo
Modal/Colab cũ là lịch sử, không phải hướng dẫn khởi chạy hiện hành. Fine-tune/
QLoRA/Base–SFT và ACD đã bị loại hẳn khỏi phạm vi theo
[ADR0097](docs/decisions/0097-remove-training-acd-scope.md), không để làm sau.
Factory vẫn hỗ trợ host riêng khi chọn QWEN_REMOTE
có chủ ý; thiếu cấu hình không tự deploy hoặc đổi provider.

LLM router chọn **Hybrid (dense AITeamVN + BM25 + RRF)** hoặc **Hierarchy/BookRAG**.
Hybrid dùng index `data/indexes/standard-v1-3/`; Hierarchy dùng bundle
`data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/` (T128, mapping đã
đượcT133kiểm). Cùng pinned encoder AITeamVN 2.048.
So sánh trực tiếp nhiều quy chế có thể dùng Hybrid, không tự ép Hierarchy.
Xem [T78 plan](tasks/plan.md), [ADR-0043](docs/decisions/0043-khoi-phuc-adaptive-hybrid-bookrag.md).
Tag v0.1.0 đã phát hành vẫn giữ snapshot một retriever; thay đổi này chưa release.

Clone mới: xem [hướng dẫn cài đặt và release asset](docs/operations/github-release-v0.1.0.md)
để khôi phục bundle và tải embedding theo revision đã khóa trước khi chạy demo.
Runtime hiện tại cần thêm index v1.3; regression asset chỉ có clean Tree/manifest,
không chứa Qdrant vectors. Nếu chưa có index, chạy
`uv run edu-law-rag build-index --config configs/retrieval/standard-v1-3.yaml`.

```powershell
uv sync --locked
# Sau bước khôi phục bundle/model và cấu hình .env theo hướng dẫn:
uv run edu-law-rag bookrag-verify
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Trong terminal thứ hai:

```powershell
cd apps/web
npm ci --ignore-scripts
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Mở `http://127.0.0.1:3000`. Changelog: [CHANGELOG.md](CHANGELOG.md).


Đề tài khóa luận: **Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa
trên phương pháp RAG thích ứng**.

Trong đề tài này, “truy vấn” gồm hai việc: lấy đúng tài liệu/đoạn quy chế cần
thiết và trả lời câu hỏi dựa trên bằng chứng đã lấy được.

## Phạm vi đã khóa

- Corpus chỉ gồm ba quy chế: 3079/2010, 5115/2014 và 3626/2022.
- Bản text của 3626/2022 chỉ hỗ trợ trích xuất; bản scan vẫn là nguồn canonical
  để đối chiếu trang và citation.
- Runtime: `Clarification → LLM router → Hybrid hoặc Hierarchy/BookRAG → Answer → Verifier`.
  Câu ngoài phạm vi đi `GENERAL_LLM` và nhận lời từ chối lịch sự.
- Hierarchical v4.2 và workflow lịch sử được giữ trong evaluation offline để đối chiếu.
- Nhánh QLoRA so sánh Qwen 2B/4B và nhánh `GENERAL_LLM` ngoài phạm vi quy
  chế vẫn thuộc thiết kế đã thống nhất.

## Trạng thái hiện tại

Runtime dùng bundle BookRAG tự chứa: 1.513 tree node, 3.667 graph node và 2.726
semantic edge. Citation được chiếu về Clean Tree v1.1 và PDF canonical.
Planner/router/generator/verifier dùng Qwen remote qua factory query-time;
DeepSeek chính thức (`deepseek-flash`) chỉ giữ cho data-building/judge offline.
Cấu hình endpoint/token và key riêng nằm trong cấu hình private của backend.
Các bản graph v4.2/v5 phục vụ tái lập lịch sử. `data/processed/` chỉ
còn 10 artifact v1.1/v4.2/v5. 22 bản Tree–Graph lịch sử giữ nguyên hash ở
`output/archives/legacy-processed/` và ZIP dự phòng (đều bị Git bỏ qua).
Report v1–v4.1 cũng được giữ nguyên hash ở `output/archives/legacy-reports/`;
`data/reports/` chỉ giữ report v4.2/v5, route dev hiện hành và gold QC.
Các kết quả pilot R2 là lịch sử, không phải benchmark gold đã khóa.

Xem [trạng thái hiện tại](docs/status/current.md) trước khi bắt đầu task mới và
[Specification](docs/specs/adaptive-legal-tree-graph-rag-spec.md) để biết thiết
kế đích.

Xem [bản đồ artifact dữ liệu](data/README.md) trước khi dùng hoặc dọn các file
Tree–Graph cục bộ.

## Cấu trúc repo hiện có

```text
edu-law-chatbot/
├── configs/                  # cấu hình data, evaluation, retrieval và graph
├── data/
│   ├── main_data/            # nguồn đã khóa, không sửa
│   ├── interim_markdown/     # Markdown/candidate/report dữ liệu dẫn xuất
│   ├── processed/            # clean Tree, Graph và mapping đã publish
│   ├── indexes/              # BookRAG serving bundle và index baseline local
│   └── graph_extraction/     # batch/review/provenance Graph; có _archive
├── output/archives/          # artifact v1–v4.1 + ZIP, local/ignored
├── docs/                     # intent, ADR, spec, kiến trúc và trạng thái
├── packages/                 # data_pipeline, rag_engine, eval_harness, query_api
├── apps/                     # FastAPI entrypoint và Next.js web demo
├── references/papers/        # bài báo tham khảo lưu cục bộ
├── tasks/                    # kế hoạch và backlog có acceptance criteria
├── AGENTS.md                 # quy tắc cho người và coding agent
└── pyproject.toml            # dependency, CLI và cấu hình công cụ
```

API/web đã nằm trong `apps/` và `packages/query_api/`; QLoRA chỉ tạo khi task
tương ứng có code/test thật. Quy tắc đặt file chi tiết nằm tại
[Repository layout](docs/architecture/repository-layout.md).

## Chạy pipeline và kiểm tra

Yêu cầu Python 3.11–3.12 và `uv`.

```powershell
uv sync
uv run edu-law data --help
uv run edu-law data prepare-markdown
uv run edu-law data build-tree-candidates
uv run edu-law data prepare-tree-audit
uv run pytest packages/data_pipeline/tests -q
uv run ruff check packages/data_pipeline
uv run mypy packages/data_pipeline/src
uv run pytest packages/rag_engine/tests -q
uv run ruff check packages/rag_engine
uv run mypy packages/rag_engine/src
uv run edu-law-rag visualize-graph --graph data/processed/clean-graph-v4-2.json --clean-tree data/processed/clean-tree-v1-1.json --mapping data/processed/entity-tree-mapping-v4-2.json --redirects data/graph_extraction/entity-redirects-v4-1.json --report data/reports/clean-graph-v4-2-topology.json --html data/reports/clean-graph-v4-2-visualization.html
```

Lệnh VLM cần cấu hình hợp lệ và phải được chủ động cho phép; unit test không gọi
mạng.

## Dữ liệu nào được xóa?

Có thể dọn sau khi dừng tiến trình sử dụng: `__pycache__/`, `.pytest_cache/`,
`.mypy_cache/`, `.ruff_cache/`, `*.egg-info/` và `.coverage`.
`tmp/` có cả cache lẫn evidence nghiên cứu; rà từng thư mục trước khi xóa.

Không xóa khi chưa có bản sao: `data/main_data/`. Không coi
`data/interim_markdown/` là cache trong giai đoạn hiện tại vì đây là kết quả
pipeline duy nhất đang được dùng; chỉ tái tạo/xóa nó khi đã xác nhận đầu vào và
lệnh pipeline hoạt động.

## Đọc tài liệu theo thứ tự

1. [Mục tiêu và phạm vi](docs/intent/edu-law-chatbot.md)
2. [Các quyết định kiến trúc](docs/decisions/)
3. [Specification](docs/specs/adaptive-legal-tree-graph-rag-spec.md)
4. [Kế hoạch](tasks/plan.md) và [backlog](tasks/todo.md)
