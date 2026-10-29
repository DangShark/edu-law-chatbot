# Pipeline PDF sang Markdown

## Sửa lỗi trích xuất của clean Tree (26/10/2026)

`edu-law data correct-clean-tree --corrections <file> --output <file mới> --report <file mới>`
(`edu_law_data/source_corrections.py`) sửa lỗi OCR/trích xuất đã kiểm trên ảnh PDF canonical. Mỗi bản sửa nêu node,
đoạn `sourceText` cần thay (phải xuất hiện đúng một lần và nằm trong một fragment), nội dung đúng, trang canonical và lý
do; `normalizedText` được chuẩn hóa lại, `sourceTextSha256` tính lại, Tree được validate; Tree đầu vào không bị ghi đè.
Bản đầu: [source-corrections-v1-2.json](../../data/interim_markdown/tree_audit/source-corrections-v1-2.json) bỏ dấu chấm
OCR thêm sau "đơn đề nghị" ở Điều 33.3.c/2014 (PDF tr.34) → `data/processed/clean-tree-v1-2.json`
(sha `76d8a9df…`), báo cáo `data/reports/clean-tree-v1-2/correction-report.json`; chỉ node đó đổi. **User 26/10: dùng v1-2 từ nay**;
bundle, index và release phục vụ đã được dựng lại trên v1-2 (xem `packages/rag_engine/README.md`).

## Bổ sung thứ tự nguồn

Parser lưu `sourceFragments` (`sourceOrder`, `text`, `canonicalPage`) trên node.
Các dòng của node cha có thể nằm trước và sau node con; consumer phải ghép theo
sourceOrder khi tạo toàn Điều. Không dùng thứ tự cha–con để tái dựng văn bản.
`enrich_published_tree_order` chỉ chuyển review cũ sang bản có fragment nếu tất cả
ID, nội dung, provenance và metadata cũ giữ nguyên. Bản sửa lỗi nằm tại
`data/processed/clean-tree-v1-1.json`; `clean-tree.json` được giữ nguyên để so sánh.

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

Khi cả ba Markdown đã `complete`, dựng candidate Tree xác định bằng lệnh không gọi
API và không đọc `.env`:

```powershell
uv run edu-law data build-tree-candidates
```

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
- `tree_candidates/candidate-tree.json`: ba Tree candidate chưa được kiểm duyệt.
- `reports/tree-candidate-validation.json`: hash, node count và trạng thái gate;
  `llmAuditStatus` phải còn `NOT_STARTED` trước T12.
- `tree_audit/audit-manifest.json`: danh sách target, context policy và mẫu node
  bắt buộc human review, được khóa bằng candidate hash.
- `tree_audit/audit-report.json`: tiến độ/kết quả Qwen audit có thể chạy tiếp.
- `tree_audit/review-suggestions.json`: gợi ý adjudication không có thẩm quyền,
  khóa bằng hash và có thể resume/luân chuyển model hoặc phương pháp offline.
- `tree_audit/human-review.json`: biểu mẫu quyết định của người thực hiện khóa luận.

## Hợp đồng dữ liệu sạch

`edu_law_data.schemas` định nghĩa contract Pydantic cho clean document/node.
`segmentation`, `normalization`, `tree` và `candidates` hiện triển khai parser,
chuẩn hóa, structural validator và deterministic candidate builder. Contract gồm:

- `DOCUMENT_PART` để tách phần Quyết định ban hành khỏi Quy chế đính kèm;
- stable node identity, `parentNodeId`, `order` và `hierarchyPath`;
- cả `sourceText` và `normalizedText`;
- canonical PDF path/hash/page cùng source-text hash;
- mapping support-text → canonical scan bắt buộc cho 3626/2022;
- annotation `<!-- TREE_SCOPE: ARTICLE|CLAUSE -->` chỉ dùng sau review để
  gắn đoạn không đánh số về đúng cấp citation; comment không đi vào
  `sourceText`, bị từ chối nếu cấp đích chưa active, và từng annotation phải
  khớp SHA-256 trong `reviewed_tree_scope_annotations_sha256` của front matter;
  annotation do PDF/VLM tự chèn nhưng chưa được duyệt sẽ làm parser dừng;
- JSON public dùng camelCase, code Python dùng snake_case.

Golden fixture tại `tests/fixtures/clean/golden_documents.json` bao phủ một nguồn
PDF text, một nguồn Qwen-VL và mapping support-text của 3626. Candidate sinh ra có
stable ID, loại mục lục khỏi node nội dung và bị từ chối nếu có cycle, orphan,
duplicate ID, sai sibling order hoặc thiếu provenance. Candidate vẫn chưa phải
clean dataset đã publish.

## Qwen audit phát hiện ca đáng ngờ

`edu_law_data.suspicion_audit` là lớp kiểm tra bổ sung cho candidate Tree sau khi
parser và deterministic validator hoàn thành. Module nhận target node cùng context
liên quan, gọi Qwen bằng JSON mode và chỉ tạo finding `UNREVIEWED` thuộc allowlist.
Mỗi finding phải trích nguyên văn evidence có thật trong context; output sai schema,
bị cắt ngắn hoặc bịa evidence bị từ chối toàn bộ.

Module không sửa legal node và một report không có finding cũng không tự đổi node
thành `REVIEWED`. Workflow T12 kiểm tra Tree xác định trước mọi lời gọi mạng, audit
đủ 1.513 node theo thứ tự SHA-256 ổn định với context cục bộ tối đa 10 node và ghi
report sau từng response hợp lệ để có thể chạy tiếp. Output model bị giới hạn tối
đa 8 finding, mỗi finding tối đa 3 evidence; evidence phải trích nguyên văn trong
context. Audit dùng non-thinking JSON mode, bắt buộc `subjectNodeId` trùng target và
chỉ repair tối đa một lần. Output vẫn sai sau repair được đánh dấu
`INVALID_MODEL_OUTPUT` và chuyển thành human-review case, không trở thành finding.
Nếu phải đổi model khi resume, report giữ nguyên model của từng node đã xử lý và
chỉ dùng model mới cho target còn lại. `models` lưu toàn bộ model theo thứ tự sử
dụng; `model` được giữ tương thích ngược và là model đầu tiên. Không xem các phần
target khác nhau này như một thí nghiệm so sánh model.

Luồng chạy:

```powershell
# Offline: validate Tree và tạo manifest. Lệnh này không đọc .env, không gọi API.
uv run edu-law data prepare-tree-audit

# Live opt-in: nên thử lô nhỏ rồi lặp lại; report tự tiếp tục từ node kế tiếp.
uv run edu-law data audit-tree-candidates --limit 10
uv run edu-law data audit-tree-candidates --limit 100

# Chỉ dùng sau khi audit completed=true.
uv run edu-law data prepare-tree-review
# Thử lô nhỏ rồi resume; lệnh không sửa human-review.json.
uv run edu-law data suggest-tree-review --limit 10
# Khi API hết quota: chỉ bác false positive chắc chắn, ca mơ hồ vẫn chuyển người duyệt.
uv run edu-law data suggest-tree-review --offline-conservative
# Đối chiếu PDF canonical rồi sửa quyết định PENDING trong human-review.json.
uv run edu-law data publish-clean-tree
```

Human review gồm toàn bộ finding, node có bảng/công thức, node qua nhiều trang,
stable-ID lặp, marker cần review và mẫu phân tầng theo document/node type/extraction
method. Finding `CONFIRMED` hoặc node `REQUIRES_CORRECTION` chặn publish: phải sửa
Markdown/parser, tạo candidate mới và audit lại. Chỉ quyết định người thật mới đổi
node mẫu sang `REVIEWED`; việc Qwen không tìm thấy lỗi không tạo phê duyệt ngầm.
`review-suggestions.json` chỉ là tài liệu hỗ trợ: `SUGGEST_REJECT`,
`SUGGEST_CONFIRM` và `NEEDS_HUMAN_REVIEW` không tương đương quyết định của người
thực hiện. Output thiếu finding, sai schema hoặc evidence không tồn tại được ghi
`INVALID_MODEL_OUTPUT`; publisher hoàn toàn không đọc artifact gợi ý này.

Khi candidate đổi sau hiệu đính, report Qwen cũ chỉ được tái dùng cho context
được chứng minh không đổi. Context bị ảnh hưởng phải ghi
`CONTEXT_INVALIDATED_AFTER_CORRECTION`, chuyển vào review bắt buộc và được
thống kê riêng với `INVALID_MODEL_OUTPUT` trong quality report.

Cấu hình model/base URL nằm trong environment để có thể đổi theo quota, region hoặc
snapshot mà không sửa business logic. Khi đổi model giữa một audit, per-node
provenance và danh sách `models` bắt buộc phải được giữ theo ADR-0006. Không commit
`.env` hoặc API key. `QWEN_AUDIT_ENABLE_THINKING` mặc định là `false`; chỉ đặt
`true` cho model từ chối non-thinking mode nhưng vẫn hỗ trợ JSON mode.

Nguồn API chính thức:

- [Danh sách model Alibaba Model Studio](https://www.alibabacloud.com/help/en/model-studio/models)
- [Qwen structured output](https://www.alibabacloud.com/help/en/model-studio/qwen-structured-output)
- [Qwen thinking mode](https://www.alibabacloud.com/help/en/model-studio/deep-thinking)

## Kiểm tra mã

```powershell
uv run pytest packages/data_pipeline/tests -q
uv run ruff check packages/data_pipeline
uv run mypy packages/data_pipeline/src
```
