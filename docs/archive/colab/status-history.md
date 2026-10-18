> HISTORICAL / RETIRED. Các gate Colab chưa đạt đã bị hủy theo ADR-0050.


## 03/10/2026 — T79H6: BF16 mặc định, bộ upload mới; chờ Colab thật

Theo [ADR-0049](../../decisions/0049-qwen-bf16-default-and-explicit-fp16-override.md),
backend/app/notebook mặc định `bfloat16`; CUDA/GPU L4 hoặc A100 và BF16 preflight
trước tokenizer/weights. `float16` chỉ override chủ động. Giữ native 262144 gồm
prompt + output reserve, prefill 2048/cache/SDPA, greedy/non-thinking và Adaptive.

RED 7 failure → GREEN 26 profile tests; focused **407 PASS**, full **953 PASS
(89,76s)**, một dependency warning cũ. Ruff lint PASS, format 5 tệp sửa PASS;
strict mypy Python 3.12 **159 source files PASS**. Global format còn 72 tệp
không thuộc phần code sửa H6; không thay đổi chúng. Tiny random Qwen BF16 CPU
với Transformers 5.18.0 + Torch 2.14.0: chunks 1/4/8/16/cache/greedy/second prompt
parity và finite logits PASS; không tải weights hoặc dùng GPU local.

Bộ upload `tmp/t79h6/`: notebook sạch output, ZIP 14 source/config + manifest,
SHA-256 `36c6f09f3d1718927ac84adfd4fb7e9f059c4ce8e404db9b6a9f4af1dc2a094f`.
Equality/hash/syntax/import isolated PASS; giữ nguyên bộ FP16 T79H5 và các edit
đã có. Không đọc/sửa `.env`, gọi vendor hoặc mở tunnel. Colab BF16/full 256K/
HTTPS/full-flow/quality/latency chưa chạy; T79 live gates vẫn mở.
Xem [báo cáo](colab-bf16-implementation-20261003.md),
[plan](colab-host-audit-plan.md) và [runbook](colab-qwen-query-time.md).

## 02/10/2026 — T79H5: audit host FP16/prefill và source bundle, chờ Colab thật

Người thực hiện yêu cầu rà soát code host Qwen, lập plan và triển khai; xác nhận
L4 24GB và cho phép A100 40GB. Theo
[ADR-0048](../../decisions/0048-qwen-fp16-bounded-prefill-and-reproducible-bundle.md),
default chuyển BF16 → FP16, context 262144 giữ nguyên, GPU L4/A100 chọn rõ.
Prefill bounded 2048 với incremental cache/SDPA và explicit attention mask;
không dùng generic chunked generate 5.18 vì slicing position IDs 2D không hợp
Qwen 3D. Không cắt prompt/reserve hoặc đổi EOS/JSON/verifier/retrieval gates.

Remote timeout 240s, override qua factory; host deadline override rõ. API/CLI
source ZIP allowlist từ working tree + manifest nội/ngoại. Notebook kiểm hash
trước extraction, bỏ hash hotfix cũ, chặn stale kernel modules. Giữ các cờ ngrok
True của working copy; output cũ backup trong tmp rồi bỏ khỏi notebook giao.

Verification: baseline 182 PASS; RED profile 20 failure, missing prefill/bundle,
timeout 6 failure, notebook tamper/hash 2 failure. Focused GREEN 401 PASS;
full **948 PASS (88,90s)**, một dependency warning đã có; Ruff/format PASS và
strict mypy Python 3.12 PASS **159 files**. Tiny random Qwen CPU, đúng
Transformers 5.18.0, FP32/FP16 + chunks 1/4/8/16 và prompt kế tiếp cache parity
PASS; không phải weights Qwen 4B/CUDA hay đánh giá chất lượng pháp lý.

Gói upload mới `tmp/t79h5/colab-qwen-source.zip`, 14 source/config files + internal
manifest, SHA-256 `4c666e9bf709da20f6631e05c6aeb242342ee030123774293acab46f9cbed454`.
Source-byte equality/hash/Python syntax, isolated import không Torch/ngrok/retrieval
và notebook clean-output/syntax PASS. Notebook giao `tmp/t79h5/colab-llm-host.ipynb`.
Không dùng các ZIP lịch sử T79H2/H3/H4 cho bản FP16 này.

Không đọc/sửa `.env`, tải model local hoặc mở tunnel/gọi vendor. Thư viện CPU
probe riêng trong tmp, không sửa uv/.venv. Code/bundle đã offline verified;
chưa có trace Colab mới, chưa xác nhận full 256K VRAM/latency/FP16 stability.
T79F tổng deadline/cancellation/dedup và T79G/H live quality/activation vẫn mở.
Xem [audit](colab-host-audit-20261002.md),
[plan](colab-host-audit-plan.md) và
[runbook](colab-qwen-query-time.md).

## 02/10/2026 — T79H4: sửa native context/ZIP; tmp cleanup chưa thực thi

Đã tái hiện đúng câu quy đổi điểm 2010: Hybrid route/retrieval thành công nhưng
generation nhận HTTP 422 CONTEXT_LIMIT. Model card và config checkpoint pin
xác nhận native 262.144; pilot notebook/app/backend đặt 32.768 là giới hạn vận hành
cũ, không phải giới hạn model. [ADR-0047](../../decisions/0047-qwen-native-context-and-source-zip.md)
đồng bộ default native, giữ explicit smaller profile và strict prompt sau template
+ toàn output reserve/OOM/JSON/truncation gates. Không tăng output/retrieval budget,
không cắt bằng chứng. Full 256K fit L4 **chưa được đo**.

Client đọc bounded context error envelope, workflow trả PROVIDER_CONTEXT_LIMIT
với thông báo rõ; auth/transport vẫn khác, không echo raw error/token. Giữ user
ngrok toggles/output trong notebook; unit tests chọn config rõ, không phụ thuộc
toggle vận hành. Không đổi Hybrid/BookRAG/embedding/corpus/gold hoặc DeepSeek offline.

Verification: RED defaults/notebook/error mapping → GREEN 359 focused,
full **905 PASS** (81,65s, một warning cũ), Ruff/format PASS, strict mypy Python
3.12 explicit-package-bases PASS **159 source file**. Mutation context-code guard
bị 3 tests bắt; đã khôi phục, 7 context tests PASS. ZIP root tmp trước đây có qwen.py
cũ, nay 14 file/54.065 byte khớp working tree, hash/syntax/isolated import PASS.
SHA-256 `2bbcca3f3a7b6cadcbde72a23c321d35240fc56240fd58c8bd5a6c5ab767a6e9`;
manifest từng file bên cạnh. ZIP cũ backup tại tmp/t79h4/previous-source.zip.

Cleanup: inventory 78 pytest/bytecode folder, 59.770 file/2.414.178.001 byte;
execution policy chặn lệnh xóa trước thực thi, **chưa xóa folder nào**. Không
bypass hay đổi ACL; report/release/backup/thư mục không truy cập được giữ nguyên.
Không đọc/sửa .env hoặc tải weights local. Live host Colab chưa nhận source mới;
người thực hiện cần upload notebook/ZIP rồi restart kernel/host/local API.
T79H4 cleanup và T79 full-flow/quality/VRAM/recovery gates vẫn mở.

## 02/10/2026 — T79H3: kết nối HTTPS cho demo đã có code, chờ activation ngrok

Người thực hiện báo notebook/JSON smoke Colab chạy thành công sau EOS fix và
xác nhận đã có ngrok. [ADR-0046](../../decisions/0046-colab-interactive-demo-https.md)
chọn ngrok HTTPS cho demo tương tác opt-in, không production/24/7/keep-alive.
Web/API/retrieval giữ local; Qwen query-time trên Colab, DeepSeek offline không đổi.

`serving/demo_connection.py` sở hữu listener/pending-start, kiểm local/public
health/auth/checkpoint, HTTPS origin allowlist/no redirects, lỗi SDK sanitized,
deadline và đóng đúng listener. Notebook mới mặc định tắt; chỉ bật sau readiness/
JSON smoke + người thực hiện xác nhận policy/privacy/capture. Authtoken nhập kín
riêng với bearer host; stop đóng tunnel trước host/token. Không đổi frontend,
`.env`, corpus/gold/index, ngưỡng verifier hoặc model profiles.

Verification offline: module RED missing import; notebook RED 7 failure → GREEN;
full bản cuối **890 pytest PASS** (93,15s; một dependency warning đã có), Ruff/format PASS,
strict mypy Python 3.12 PASS 158 source file. Mutation auth guard bị 13 tests bắt,
đã khôi phục. ZIP mới `tmp/t79h3/colab-qwen-source.zip`, 14 file/52.714 byte khớp
working-tree source; không chứa secrets/weights và không lấy HEAD cũ.
Review thêm RED 2 stale-smoke tests → reset khi start/readiness, full bản cuối
PASS; ZIP import/syntax isolated PASS, không import Torch/ngrok.

Không mở endpoint/inference GPU/vendor trong lượt này. Smoke Colab được ghi nhận
từ người thực hiện, không phải đo pháp lý/latency. Live URL/config/backend-to-Colab,
web cả hai nhánh và T79F/G/H recovery/quality vẫn mở; không đánh dấu T79 hoàn tất.
Xem [runbook](colab-qwen-query-time.md) mục 3–4 để kích hoạt demo.

## 02/10/2026 — T79H2: Qwen chat EOS hotfix, chờ smoke Colab sau sửa

Người thực hiện cung cấp output live: import lớp Qwen trong process mới PASS;
non-thinking smoke sinh `{"ok":true}<|im_end|>\n` rồi `INVALID_FINAL_JSON`.
Đối chiếu revision pin cho thấy model EOS là endoftext, tokenizer EOS là im_end.
Backend nay truyền union EOS model/tokenizer vào generation và dùng cùng tập
để kiểm stop/bỏ terminal token. Parser JSON/thinking vẫn strict; không xóa token
trong text, không nhận output truncated/timeout, không đổi prompt/model/dependency.

Giữ cell diagnostic/outputs của người thực hiện nhưng HTTP diagnostic chuyển
opt-in và stop mặc định False để Run all chỉ gửi một inference và giữ host chạy.
ZIP source mới ở `tmp/t79h2/colab-qwen-source.zip` (ignored), 12 file khớp byte
working tree, không ghi đè ZIP cũ. Phải upload gói mới rồi restart host trên Colab;
`git archive HEAD` trước commit sẽ lấy code cũ. Full activation/transport/quality
gate T79 vẫn mở; root cause có trace do người dùng cung cấp, chưa smoke GPU sau fix.

Verification: RED 7 generation failure → 20 generation tests PASS, 2 diagnostic
tests RED/GREEN; focused 302 và full **848 PASS** (98,43s; một dependency warning).
Ruff/format PASS, strict mypy PASS 157 source file. Mutation chat-EOS guard bị
3 test bắt, nguồn đã phục hồi và 20 tests PASS; ZIP khớp từng file working tree.
Không gọi mạng/weights/GPU trong tests, không sửa `.env`/corpus/index/gold.

## 02/10/2026 — T79: Qwen query-time đã wiring; chờ Colab live pilot

Người thực hiện chốt Qwen3.5-4B trên Colab Pro/L4 cho toàn bộ LLM query-time;
DeepSeek giữ ở data-building/extraction/review và LLM-as-a-judge offline.
[ADR-0045](../../decisions/0045-colab-remote-inference-query-time.md) ACCEPTED cho code;
[contract](colab-remote-llm-inference-v1.md) và
[runbook](colab-qwen-query-time.md) phân biệt implementation/live gates.

Runtime/CLI nay dùng remote factory cho decision/fast/deep/planner; host text-only
BF16 một checkpoint, revision/tokenizer pin, greedy temperature=0, non-thinking
mặc định. Host đếm prompt sau template + output reserve, không cắt context âm thầm.
Giữ cả Hybrid và Hierarchy/BookRAG, pinned AITeamVN, citation/verifier/repair.
Mock E2E kiểm hai nhánh qua remote adapter, không có vendor request.

Chưa đọc/sửa `.env`, tải weights hoặc chạy trên L4, chưa mở tunnel. Cấu hình cũ
chỉ có key DeepSeek **không đủ cho chat**; thiếu REMOTE_LLM_* fail trước network.
Client không tự dùng DeepSeek khi Colab tắt. Lệnh web/API giữ nguyên nhưng cần
remote endpoint hợp lệ để trả lời. DeepSeek offline vẫn hoạt động theo contract cũ.

T79 tổng thể còn mở: transport/policy, cài sạch L4/dependency lock/VRAM/context,
workflow deadline/cancellation/dedup/restart và quality/latency development.
Không coi mock tests là chất lượng pháp lý hoặc benchmark; không đóng T78G/H.
Verification: full **798 test PASS** (80,04s; một dependency warning), Ruff PASS,
strict mypy Python 3.12 PASS **157 source file**. Chi tiết và giới hạn tại runbook.

T79H1 sửa vòng đời notebook sau báo lỗi transport: chỉ một token input `getpass`,
chặn start trùng/cổng bận và đổi source/token khi host sống; log startup riêng;
authenticated readiness có deadline/process-exit trước smoke; stop opt-in nên
Run all không tắt host. Giữ cell GPU/ZIP của người thực hiện; output cũ được xóa
khỏi bản chạy, snapshot trước sửa lưu ignored trong `tmp/t79h1-notebook-backup/`.
Verification offline: RED 20 failure → 28 notebook tests PASS; full **826 PASS**
(75,11s, một dependency warning), Ruff notebook/packages/apps PASS, mypy PASS
157 source file. Không đổi model/context/host package/source ZIP; đây không phải
xác nhận lỗi startup thật trên L4 đã hết hoặc đã mở kết nối backend local.

