# Edu-Law Chatbot

Đề tài khóa luận: **Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa
trên phương pháp RAG thích ứng**.

Trong đề tài này, “truy vấn” gồm hai việc: lấy đúng tài liệu/đoạn quy chế cần
thiết và trả lời câu hỏi dựa trên bằng chứng đã lấy được.

## Phạm vi đã khóa

- Corpus chỉ gồm ba quy chế: 3079/2010, 5115/2014 và 3626/2022.
- Bản text của 3626/2022 chỉ hỗ trợ trích xuất; bản scan vẫn là nguồn canonical
  để đối chiếu trang và citation.
- Kiến trúc nghiên cứu giữ nguyên luồng Adaptive Tree–Graph RAG:
  `Clarification → Routing → Standard RAG | Hierarchical RAG | General LLM`.
- Hai nhánh RAG phải sinh câu trả lời có bằng chứng và qua citation verifier.
- Nhánh QLoRA so sánh Qwen 2B/4B/9B và nhánh `GENERAL_LLM` ngoài phạm vi quy
  chế vẫn thuộc thiết kế đã thống nhất.

## Trạng thái hiện tại

Repo đã publish clean Tree 1.513 node và Graph v4.1 gồm 1.664 entity/2.577
relation từ đúng ba logical document. Standard RAG hybrid, graph traversal, Tree
expansion và Hierarchical RAG đã hoàn tất kỹ thuật đến Checkpoint R2-v2; pilot trên
development set đạt Recall@5 `1,0000` cho Hierarchical RAG so với `0,7708` cho
Standard RAG, không có regression top-5. Artifact/config đã được khóa kỹ thuật và
đang chờ người thực hiện phê duyệt trước khi biên soạn benchmark chính thức.
Adaptive workflow, API, web app và pipeline QLoRA chưa được triển khai. Artifact dẫn xuất
được giữ cục bộ trong `data/interim_markdown/`, `data/processed/`, `data/indexes/`,
`data/graph_extraction/` và `data/reports/`.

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
│   ├── indexes/              # local Standard RAG index
│   └── graph_extraction/     # batch/review/provenance Graph; có _archive
├── docs/                     # intent, ADR, spec, kiến trúc và trạng thái
├── packages/                 # data_pipeline, rag_engine và eval_harness
├── references/papers/        # bài báo tham khảo lưu cục bộ
├── tasks/                    # kế hoạch và backlog có acceptance criteria
├── AGENTS.md                 # quy tắc cho người và coding agent
└── pyproject.toml            # dependency, CLI và cấu hình công cụ
```

Các thư mục cho API, web và QLoRA chỉ được tạo khi task tương ứng bắt đầu có
code/test thật. Quy tắc đặt file chi tiết nằm tại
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
uv run edu-law-rag visualize-graph --graph data/processed/clean-graph-v4-1.json --clean-tree data/processed/clean-tree.json --mapping data/processed/entity-tree-mapping-v4-1.json --redirects data/graph_extraction/entity-redirects-v4-1.json --report data/reports/clean-graph-v4-1-topology.json --html data/reports/clean-graph-v4-1-visualization.html
uv run edu-law-eval hierarchical-pilot --hierarchical-config configs/retrieval/hierarchical-v4-1.yaml --graph data/processed/clean-graph-v4-1.json --mapping data/processed/entity-tree-mapping-v4-1.json --redirects data/graph_extraction/entity-redirects-v4-1.json --isolate-audit data/graph_extraction/selective-isolate-cleanup-plan-v4-1.json --output data/reports/hierarchical-rag-pilot-v4-1.json
```

Lệnh VLM cần cấu hình hợp lệ và phải được chủ động cho phép; unit test không gọi
mạng.

## Dữ liệu nào được xóa?

Có thể xóa bất cứ lúc nào: `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`,
`.ruff_cache/`, `*.egg-info/`, `.coverage` và `tmp/` vì chúng được sinh lại.

Không xóa khi chưa có bản sao: `data/main_data/`. Không coi
`data/interim_markdown/` là cache trong giai đoạn hiện tại vì đây là kết quả
pipeline duy nhất đang được dùng; chỉ tái tạo/xóa nó khi đã xác nhận đầu vào và
lệnh pipeline hoạt động.

## Đọc tài liệu theo thứ tự

1. [Mục tiêu và phạm vi](docs/intent/edu-law-chatbot.md)
2. [Các quyết định kiến trúc](docs/decisions/)
3. [Specification](docs/specs/adaptive-legal-tree-graph-rag-spec.md)
4. [Kế hoạch](tasks/plan.md) và [backlog](tasks/todo.md)
