# Pipeline PDF sang Markdown

Pipeline chỉ xử lý ba văn bản đã khóa trong `configs/data/corpus.yaml`. PDF nguồn
trong `data/main_data/` được coi là bất biến; toàn bộ artifact dẫn xuất được ghi vào
`data/interim_markdown/`.

## Luồng xử lý

1. Kiểm tra allowlist, số trang và SHA-256 của từng PDF.
2. Phân loại từng trang thành `TEXT`, `SCAN`, `MIXED` hoặc `FAILED`.
3. Chọn nguồn trích xuất:
   - Quyết định 3079/2010: text layer của PDF canonical.
   - Quyết định 3626/2022, trang canonical 2-53: bản text hỗ trợ, ánh xạ
     `support_page = canonical_page - 1` và kiểm chứng bằng ba anchor.
   - Quyết định 5115/2014 và trang canonical 1 của 3626/2022: ảnh 300 DPI chờ
     Qwen-VL-Max.
4. Chuẩn hóa bảo toàn nội dung, nhận dạng Chương/Mục/Điều và gắn marker trang.
5. Ghi raw text, hash nguồn, route manifest, hàng đợi VLM và Markdown tổng hợp.

Không dùng document có `status: partial` để lập index. Một trang có
`[KHÔNG ĐỌC ĐƯỢC]` được đánh dấu `FAILED` và đưa vào `review_required_pages`;
pipeline không tự coi trang đó là hoàn tất.

## Cài đặt và chạy

```powershell
uv sync
uv run edu-law data prepare-markdown
```

Lệnh trên không cần API key. Nó trích xuất phần có thể xác định chắc chắn, render
ảnh cho 51 trang scan và tạo `manifests/vlm-queue.json`.

Khi có thông tin Qwen-VL-Max, sao chép các biến cần thiết từ `.env.example` sang
`.env`. `QWEN_VL_BASE_URL` phải là OpenAI-compatible base URL đúng với region và
workspace của tài khoản Alibaba Model Studio; không dùng một URL mặc định đoán sẵn.

Nên thử một trang trước để kiểm tra tài khoản, model và chi phí:

```powershell
uv run edu-law data vlm-extract --limit 1
uv run edu-law data prepare-markdown
```

Sau khi kiểm tra kết quả trang thử, chạy phần còn lại rồi dựng lại Markdown tổng hợp:

```powershell
uv run edu-law data vlm-extract
uv run edu-law data prepare-markdown
```

`vlm-extract` mặc định bỏ qua kết quả đã tồn tại, nên có thể chạy tiếp sau khi bị
gián đoạn. Chỉ dùng `--overwrite` khi chủ động muốn gọi lại và ghi đè kết quả cũ.

## Artifact chính

- `documents/*.md`: Markdown tổng hợp theo logical document.
- `pages/<document_id>/*.md`: Markdown từng trang, phù hợp để rà soát.
- `raw_text/<document_id>/*.txt`: text nguyên bản trước bước định dạng.
- `rendered/<document_id>/*.png`: ảnh gửi cho VLM.
- `vlm_results/<document_id>/*.md`: bản chép Qwen-VL-Max, có thể sửa thủ công sau
  khi đối chiếu PDF.
- `manifests/main-data-inventory.json`: nguồn, vai trò, kích thước và SHA-256.
- `manifests/extraction-routes.json`: phương pháp và provenance từng trang.
- `reports/prepare-markdown.json`: trạng thái hoàn tất/toàn bộ trang chờ xử lý.
- `reports/vlm-batch.json`: số trang đã gọi, bỏ qua và cần rà soát.

## Kiểm tra mã

```powershell
uv run pytest packages/data_pipeline/tests -q
uv run ruff check packages/data_pipeline
uv run mypy packages/data_pipeline/src
```
