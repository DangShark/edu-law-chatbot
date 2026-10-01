# Cài prototype v0.1.0 từ GitHub

Ngày: 01/10/2026. Repository: `DangShark/edu-law-chatbot`.

## Clone và dependency

Yêu cầu Git, Python 3.12, uv và Node.js 22 trở lên.

```powershell
git clone https://github.com/DangShark/edu-law-chatbot.git
cd edu-law-chatbot
git checkout v0.1.0
uv sync --locked
```

## Dữ liệu release

Tải các asset từ [release v0.1.0](https://github.com/DangShark/edu-law-chatbot/releases/tag/v0.1.0):

- `edu-law-runtime-v0.1.0.zip`: serving bundle BookRAG, source/provenance/mapping,
  citation tree và vector entity/family; đủ cho demo với corpus PDF trong Git.
- `edu-law-regression-data-v0.1.0.zip`: dữ liệu regression lịch sử dùng cho full
  pytest; không cần cho demo. Không chứa model, API key hoặc output pytest.
- `SHA256SUMS.txt`: checksum của hai ZIP, kiểm bằng `Get-FileHash` trước khi giải nén.

Chỉ giải nén vào bản clone mới; không ghi đè workspace có artifact đang chỉnh sửa.

```powershell
Get-FileHash -Algorithm SHA256 .\edu-law-runtime-v0.1.0.zip
Expand-Archive .\edu-law-runtime-v0.1.0.zip -DestinationPath .
# Nếu cần chạy full regression:
Expand-Archive .\edu-law-regression-data-v0.1.0.zip -DestinationPath .
uv run edu-law-rag bookrag-verify
```

Các ZIP giữ nguyên byte artifact, không đổi review status. Dữ liệu candidate và
đánh giá development không được nâng thành human-reviewed gold.

## Embedding local

Model không đưa vào Git hoặc ZIP. Tải revision đã khóa rồi gọi API import model
của package; lần tải đầu cần mạng và khoảng 2,2 GiB cho weights.

```powershell
uv run python -c "from pathlib import Path; from huggingface_hub import snapshot_download; from edu_law_rag.retrieval.bookrag.bundle import MODEL_ID, MODEL_REVISION; from edu_law_rag.retrieval.bookrag.encoder import MODEL_FILES, import_model; source = snapshot_download(MODEL_ID, revision=MODEL_REVISION, allow_patterns=list(MODEL_FILES)); import_model(Path(source), Path('data/model_cache/bookrag-aiteamvn-dea33aa1'))"
```

Lệnh import yêu cầu thư mục đích mới. Runtime về sau dùng local-only; model-manifest
khóa hash weights/tokenizer. Contract: 1.024 chiều, no-prefix, normalized và
2.048 token/text. Không cần cài hoặc tham chiếu `D:/BookRAG`.

## Cấu hình và demo

Tạo `.env` từ `.env.example`, điền `DEEPSEEK_API_KEY` cho generator/verifier và
`FPT_API_KEY` hoặc `FPT_LLM_API_KEY` cho planner. Giữ tên model/base URL trong
template. Không đưa key vào Git hoặc giao diện client.

```powershell
Copy-Item .env.example .env
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Terminal thứ hai:

```powershell
cd apps/web
npm ci --ignore-scripts
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Mở `http://127.0.0.1:3000`; health ở `http://127.0.0.1:8000/api/v1/health`.

## Verification

Sau khi khôi phục regression asset:

```powershell
New-Item -ItemType Directory -Path tmp -Force | Out-Null
uv run pytest -q --basetemp=tmp/regression -p no:cacheprovider
uv run ruff check packages apps/api
uv run mypy --python-version 3.12
cd apps/web
npm test
npm run lint
npm run typecheck
npm run build
```

Unit tests dùng fake provider, không gọi API thật. Các result/latency trong
`bookrag-integration-20261001.md` là development/smoke, chưa phải benchmark cuối.
