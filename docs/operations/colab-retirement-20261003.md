# T80 — Ngừng host Colab trước khi chuyển Modal

Ngày 03/10/2026, theo yêu cầu trực tiếp; [ADR-0050](../decisions/0050-retire-colab-host-before-modal.md).

## Kết quả rà soát và dọn

Import audit xác nhận `serving/` chỉ có consumer là entrypoint/notebook và test
host. Đã gỡ khỏi cây đang dùng: `apps/llm_host`, toàn bộ `serving/` source và test,
notebook, source ZIP builder/manifest, ngrok lifecycle và hai dependency pins.
Đã bỏ hai thư mục notebook/config host rỗng. uv dependencies/lock không đổi.

Giữ `providers/remote.py`, factory/wiring cho mọi query-time role, revision pin,
readiness/JSON/truncation/context/error guards và không fallback vendor.
Thông báo lỗi context nay chỉ tới dịch vụ LLM remote, không yêu cầu restart
Colab. URL fake trong test chuyển sang `remote.example`; test auth/revision/
payload/JSON/E2E Hybrid/Hierarchy vẫn chạy, không gọi endpoint thật.

Intent/Spec/README/layout/status/backlog dùng ADR-0050 và contract client remote.
T79/H1–H6 live gates bị hủy theo yêu cầu; các kết quả cũ ở `docs/archive/colab/`,
có nhãn lịch sử. ADR-0045–0049 giữ truy vết và được đánh dấu superseded phần host.
Không coi test cũ hoặc chưa chạy live là đạt acceptance GPU/pháp lý.

## Artifact và xóa thủ công

Folder duy nhất cho phần Colab cần tự xóa:
`tmp/_delete-manually-colab-20261003/` (Git ignore). README và hai manifests ở
đó mô tả snapshot source đang sửa, tài liệu/template trước sửa và tám artifact
roots (T79H1–H6, root ZIP/manifest). Lệnh xóa recursive bị công cụ từ chối
`blocked by policy`; move tất cả tám roots đã thành công. Không đổi ACL hoặc kill process.

Báo cáo `tmp/query-token-audit-20261003/` giữ nguyên kết quả; thư viện tokenizer
probe chuyển từ T79H6 về đó và script đếm token đổi path để tái lập độc lập.
Corpus, index, local embedding, backup/release/report khác và QLoRA không bị dọn.
Các pytest folder bị khóa từ lần dọn trước không thuộc host Colab, giữ nguyên.

## Verification

RED: test thông báo context tái hiện phụ thuộc Colab; thêm test vendor key không
thể thay remote config thiếu trước HTTP client/network. GREEN focused: 265 PASS,
Ruff PASS, scoped format 3 tệp PASS; strict mypy Python 3.12: 152 source files PASS.
Full **795 PASS (108,70s)**, một dependency deprecation warning cũ.

Residual audit: 319 code/config files không còn host import hoặc Colab/ngrok text;
13 đường dẫn retired không tồn tại, current docs không link về code/artifact đã
gỡ. `.env.example` chỉ đổi chú thích, assignments nguyên vẹn; `uv.lock` không diff.
Các nhắc tới Colab còn lại là notice đã ngừng và lịch sử có nhãn rõ.

Source provider chat/remote/telemetry giữ nguyên từng byte so với ZIP H6. Chạy
lại tokenizer diagnostic sau chuyển thư viện: input 29994/9908 token, report
bằng từng byte với bản trước chuyển. Không chạy lại retrieval hoặc LLM thật.
Evidence ở `tmp/t80-verify/`: full-tests.log, residual-audit.json,
preserved-artifacts.json và verification.json; folder đã Git ignore.

159 test chuyên biệt cho host đã được ngừng cùng implementation; không skip test
hoặc hạ các gate client/workflow/API để đạt PASS. Test count full sẽ phản ánh
việc gỡ capability này và một test bảo vệ remote config mới:
953 − 159 + 1 = 795. T80: COMPLETED_WITH_MANUAL_DELETE_FOLDER.

## Trạng thái sau dọn

Chưa triển khai Modal. API/web/retrieval còn dùng bình thường; sinh câu trả lời
cần endpoint Qwen theo [contract client](../specs/remote-llm-inference-v1.md).
Host OpenAI-compatible mặc định có thể thiếu custom health/revision/template
fields; task Modal phải kiểm tương thích, EOS, BF16/context/GPU và quality/latency.
Workflow deadline/cancellation/dedup/recovery còn mở cho task host mới.

Không đọc/sửa `.env`, thay token/URL riêng hoặc gọi vendor/GPU/tunnel. Nếu `.env`
còn URL/token tunnel cũ, người thực hiện cần thay `REMOTE_LLM_BASE_URL` và
`REMOTE_LLM_TOKEN` bằng giá trị host mới khi đã triển khai; không tái sử dụng URL
cũ như cấu hình Modal. `.env.example` chỉ cập nhật chú thích remote chung.
