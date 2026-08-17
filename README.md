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

Repo mới triển khai pipeline dữ liệu PDF → Markdown. Chưa có RAG engine, graph,
API, web app hay pipeline QLoRA. Kết quả trích xuất hiện tại được giữ cục bộ tại
`data/interim_markdown/` và có thể tái tạo từ nguồn.

Xem [trạng thái hiện tại](docs/status/current.md) trước khi bắt đầu task mới và
[Specification](docs/specs/adaptive-legal-tree-graph-rag-spec.md) để biết thiết
kế đích.

## Cấu trúc repo hiện có

```text
edu-law-chatbot/
├── configs/data/             # allowlist và cấu hình corpus
├── data/
│   ├── main_data/            # nguồn đã khóa, không sửa
│   └── interim_markdown/     # artifact PDF → Markdown, không track Git
├── docs/                     # intent, ADR, spec, kiến trúc và trạng thái
├── packages/data_pipeline/   # code pipeline đang hoạt động và test
├── references/papers/        # bài báo tham khảo lưu cục bộ
├── tasks/                    # kế hoạch và backlog có acceptance criteria
├── AGENTS.md                 # quy tắc cho người và coding agent
└── pyproject.toml            # dependency, CLI và cấu hình công cụ
```

Các thư mục cho API, web, RAG, evaluation và QLoRA chỉ được tạo khi task tương
ứng bắt đầu có code/test thật. Quy tắc đặt file chi tiết nằm tại
[Repository layout](docs/architecture/repository-layout.md).

## Chạy pipeline và kiểm tra

Yêu cầu Python 3.11–3.12 và `uv`.

```powershell
uv sync
uv run edu-law data --help
uv run edu-law data prepare-markdown
uv run pytest packages/data_pipeline/tests -q
uv run ruff check packages/data_pipeline
uv run mypy packages/data_pipeline/src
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

