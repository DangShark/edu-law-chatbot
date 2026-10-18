> HISTORICAL / RETIRED. Các gate Colab chưa đạt đã bị hủy theo ADR-0050.


## T79H6 — BF16/native 256K (03/10/2026, offline verified; chờ Colab)

Người thực hiện đổi precision mục tiêu sang BF16. Xem
[plan chi tiết](colab-host-audit-plan.md#cập-nhật-yêu-cầu--ưu-tiên-bf16-t79h6-02102026).
BF16 là default backend/app/notebook theo ADR-0049, có preflight GPU, không tự fallback
FP16. Giữ context 262144, bounded prefill/cache/SDPA, L4/A100 explicit và Adaptive.
RED 7 failure → GREEN 26 profile/407 focused; full 953 PASS, Ruff lint/scoped
format và mypy 159 files PASS. Tiny random CPU BF16 cache/greedy parity PASS.
Notebook/ZIP/manifest mới `tmp/t79h6/` đã equality/hash/syntax/import verified;
T79H5 giữ FP16 lịch sử. Tiếp theo là Colab live BF16/VRAM/context/latency và hai nhánh.
Format toàn repo còn 72 tệp ngoài code sửa H6; không format lan sang chúng.

## T79H5 — Audit host FP16/native 256K (02/10/2026, kết quả lịch sử)

Theo yêu cầu FP16 trước đó, xem [plan riêng](colab-host-audit-plan.md) và
[báo cáo audit](colab-host-audit-20261002.md). Sửa FP16/profile
L4 hoặc A100 explicit, bounded prefill/cache/SDPA, timeout và deterministic
working-tree source bundle/notebook manifest. Không đổi retrieval hay `.env`.
Gate live FP16/full 256K/quality vẫn thuộc T79, không đóng bằng offline tests.

## T79H4 — Sửa context Colab và ZIP; dọn pytest tmp (02/10/2026)

Đã tái hiện câu hỏi người dùng qua workflow: clarification/router PASS, Hybrid
retrieval 10 evidence, generation HTTP 422 `CONTEXT_LIMIT`. Model native 262.144
token nhưng notebook/app/backend đặt pilot 32.768; ZIP ở tmp root còn source cũ.

1. Đối chiếu model card/config revision pin; giữ checkpoint/BF16/greedy và RAG.
2. RED tests default native context, prompt >32k + reserve, overflow fail-closed;
   HTTP mock context error tới workflow (không retry/cắt evidence/log payload).
3. GREEN backend/app/notebook dùng native 262.144, cho override rõ 8k–256k;
   không cam kết L4 fit full 256k, không bỏ OOM/deadline/JSON/truncation gate.
4. Tạo ZIP working tree allowlist mới tại `tmp/colab-qwen-source.zip`, manifest
   hash từng file và audit equality; hướng dẫn stop/upload/restart Colab/local API.
5. Kiểm kê tmp; chỉ xóa thư mục pytest/cache đã xác minh, giữ report/release,
   notebook backup và artifact không rõ mục đích. Lưu inventory trước khi xóa.
6. Focused/full pytest (basetemp tmp/t79h4-*), Ruff, mypy Python 3.12; cập nhật
   status/todo theo kết quả thật. Live Colab sau upload vẫn là gate mở.

Trạng thái: CODE_AND_ZIP_OFFLINE_VERIFIED; CLEANUP_NOT_EXECUTED_POLICY_BLOCK.
RED tái hiện defaults 32k / notebook 32k / generic error; GREEN focused 359,
full 905 PASS (81,65s; một dependency warning). Ruff/format PASS; strict mypy
`--python-version 3.12 --explicit-package-bases` PASS 159 source file. Mutation
context code bị 3 tests bắt; khôi phục nguồn, 7 context tests PASS.
ZIP 14 file/54.065 byte, SHA-256
`2bbcca3f3a7b6cadcbde72a23c321d35240fc56240fd58c8bd5a6c5ab767a6e9`,
equality/hash/syntax + isolated import PASS, không Torch/ngrok/weights.
Cleanup inventory `tmp/t79h4/cleanup-inventory.json`: 78 pytest/bytecode folder,
59.770 file / 2.414.178.001 byte; lệnh xóa bị môi trường chặn **trước thực thi**,
không có folder được xóa. Không bypass/đổi ACL. Reports/release/backup giữ nguyên.
Không đọc/sửa `.env`, tải weights local hoặc tune gold. User cần upload lại ZIP/
notebook rồi restart Colab/local backend; chưa live sau thay source.

## T79 — Qwen query-time trên Colab, DeepSeek xây dữ liệu/judge

Ngày 02/10/2026. Người thực hiện **đã yêu cầu triển khai** và chốt DeepSeek cho
xây dữ liệu/LLM-as-a-judge; toàn bộ query-time LLM dùng Qwen3.5-4B trên Colab Pro/L4.
[Contract](colab-remote-llm-inference-v1.md),
[ADR-0045 ACCEPTED](../../decisions/0045-colab-remote-inference-query-time.md).
Giữ T78G/H, gold/corpus/index và QLoRA offline; không migrate baseline ngoài repo.

### Thứ tự và checkpoint thực tế

| Task | Dependency | Acceptance và trạng thái | Verification |
| --- | --- | --- | --- |
| T79A | Model/Pro/L4 đã chọn | Contract/ADR và revision đã pin; **GPU/context/transport và ngưỡng live còn mở** | Docs chính thức, model metadata; cần live preflight/policy review |
| T79B | A contract | Host BF16 một checkpoint, JSON/capabilities/token budget có code; **chưa chạy L4** | Host auth/schema/body/context/thinking tests offline; còn warm/cold/VRAM |
| T79C | A contract | **Hoàn tất offline** remote settings/client/factory, không vendor fallback | HTTP mock RED/GREEN: auth/redirect/timeout/busy/JSON/truncation; probe đúng revision |
| T79D | C + host contract | **Hoàn tất wiring/offline** router/clarification/generation/verifier/repair | Hybrid fake E2E qua remote adapter, giữ scope/citation/API/SSE; live còn mở |
| T79E | D | **Hoàn tất wiring/offline** planner BookRAG/repair tiếng Việt + CLI chung factory | Planner tests, Hierarchy fake E2E, zero vendor requests qua mock |
| T79F | D,E | Queue 1+2, auth bounds, probe timeout và decode deadline có code; **total workflow deadline/cancellation/dedup/restart recovery còn mở** | Offline host/transport/API regression; không retry generation tự động |
| T79G | F + live gates/ngưỡng | **Chưa chạy** paired fixed-evidence/full flow, quality/latency/VRAM | Manifest/per-case outputs; judge DeepSeek offline opt-in, không tune gold |
| T79H | G đạt gate để activation | Notebook/runbook/layout đã viết; **reproduce Colab sạch và activation chưa hoàn tất** | Offline regression + notebook syntax; cần clean L4 session/live evidence |

### Code và cấu hình

- `providers/remote.py`, `query_factory.py`: một checkpoint, profiles decision/planner
  1.024, fast 8.192, deep 16.384 output token; temperature=0, non-thinking mặc định.
- `workflow/runtime.py` và CLI dùng factory này; `providers/chat.py` DeepSeek offline
  không thay. Planner prompt Việt; Hybrid/BookRAG/local AITeamVN không đổi.
- `serving/` trong rag_engine sở hữu host contract/backend; app mỏng
  `apps/llm_host/main.py`, notebook `notebooks/colab-llm-host.ipynb`.
  Không tạo package rỗng hay copy workflow lên notebook.
- `configs/llm/colab-requirements.txt` là direct-version pins của môi trường host,
  không upgrade Torch/CUDA/uv local. Revision weights/tokenizer cố định.
- Không đọc/sửa `.env`, không tải weights local, không gọi vendor hoặc mở tunnel.
  Backend mới cần REMOTE_LLM_*; key DeepSeek không được dùng thay cấu hình thiếu.

### Verification

#### T79H3 — Kết nối HTTPS cho phiên web demo (02/10/2026)

Người thực hiện báo notebook/JSON smoke đã chạy thành công trên Colab và xác nhận
đã có tài khoản ngrok. Đây là báo cáo của người thực hiện, chưa phải paired legal
evaluation. Chọn ngrok SDK cho phiên demo tương tác có người giám sát; không host
24/7, không keep-alive, không tự mở endpoint khi Run all.

1. Contract/ADR-0046: backend local giữ token; HTTPS forward riêng loopback 8010.
   Bắt buộc opt-in và xác nhận policy/privacy + tắt Traffic Inspector capture.
2. RED → GREEN module vòng đời tunnel có kiểu: preflight local, listener sở hữu
   riêng, kiểm public health/auth/model/revision trước nhận URL. Không inference
   tự động, không redirect, không lưu/echo authtoken hoặc raw lỗi SDK.
3. Notebook opt-in: dependency transport riêng; nhập authtoken kín; chặn start
   trùng; đóng listener trước stop host. Default Run all không cài SDK/mở tunnel.
4. Runbook/local config mẫu; không đọc/sửa `.env`. Giữ DeepSeek offline, hai nhánh
   Adaptive, corpus/index và API/SSE; không đổi frontend.
5. Verification offline: tests serving/providers + full pytest/Ruff/mypy; ZIP mới
   lấy working tree allowlist, không lấy HEAD cũ. Live ngrok/L4/web hai nhánh vẫn
   cần người thực hiện chạy và ghi lại; không đánh dấu T79 tổng thể hoàn tất.

Lệnh: `uv run --locked --offline pytest packages/rag_engine/tests/serving -q
--basetemp=tmp/t79h3-serving -p no:cacheprovider`, full pytest tương tự dưới
`tmp/t79h3-full`; Ruff packages/apps/notebook và strict mypy Python 3.12 như T79.

Hoàn tất code/offline: module RED missing import → GREEN; notebook RED 7 failure;
full bản cuối **890 PASS** (93,15s, một dependency warning), Ruff/format PASS và strict
mypy 158 source file PASS. Mutation auth guard bị 13 tests bắt, đã khôi phục.
ZIP working tree 14 file/52.714 byte audit byte equality, SHA-256
`8b28bd23906701a5256658769b3a8c6392d9b9e9d1f548f1c456c7a2ef4f80ad`.
Không đọc/sửa `.env`, nạp model hoặc mở tunnel ở máy agent; activation live và
full-flow/quality/recovery còn mở. JSON smoke Colab là báo cáo của người thực hiện.
Review bổ sung RED 2 stale-smoke tests → reset khi start/readiness; full bản cuối
dùng `tmp/t79h3-full-final`. ZIP import/syntax isolated PASS (12 Python + 2 txt),
không import Torch/ngrok; artifact/hash không đổi vì sửa cuối chỉ ở notebook.

#### T79H2 — Sửa EOS của lượt chat Qwen (02/10/2026)

Đầu vào tái hiện từ Colab: non-thinking sinh `{"ok":true}<|im_end|>\n`,
parser trả `INVALID_FINAL_JSON`. Metadata checkpoint pin cho thấy tokenizer EOS
là `<|im_end|>` còn `text_config.eos_token_id` là `<|endoftext|>`.
Phạm vi: generation dùng union EOS model/tokenizer; kiểm stop bằng cùng union,
bỏ đúng terminal token trước decode. Không replace special token trong text,
không nới JSON/schema/thinking/truncation gate, không đổi prompt/model/dependency.

Thứ tự: thêm test fake tensor/generation tái hiện RED → sửa backend GREEN →
full pytest/Ruff/mypy → đóng gói working-tree source vào ZIP mới trong `tmp/t79h2/`
và cập nhật runbook/status/todo. Giữ notebook/các edit của người thực hiện;
không tải weights/GPU, gọi vendor hoặc mở tunnel trong verification local.
Acceptance: chat EOS và model EOS đều stop, thinking delimiter còn nguyên;
JSON sai, chưa đóng thinking, hết token/timeout vẫn fail-closed; usage đúng;
ZIP mới chứa đúng source đã sửa, không lấy code cũ qua `git archive HEAD`.
Verification: focused `packages/rag_engine/tests/serving` + providers/workflow,
full `uv run --locked --offline pytest -q --basetemp=tmp/t79h2-full -p no:cacheprovider`,
Ruff packages/apps, strict mypy Python 3.12 như T79. Colab smoke sau upload ZIP
mới vẫn phải do người thực hiện xác nhận; không đóng T79 activation/quality.

Hoàn tất implementation/offline: RED 7 failure; GREEN 20 generation tests;
diagnostic default/readiness RED 2 failure → GREEN; focused 302 tests PASS;
full **848 PASS** (98,43s; một Starlette/httpx warning đã có), Ruff packages/apps/
notebook và format PASS, strict mypy PASS 157 source file. Review mutation đảo
điều kiện thêm chat EOS bị 3 test bắt; đã phục hồi byte nguồn và 20 tests PASS.
ZIP mới 12 file/44.043 byte khớp source, SHA-256
`dddfa770d2bfbcfd804f089b1448e0674cd1ca251a03cb18485f46d94257b041`.
Chưa commit/push, chưa smoke GPU sau fix; giữ live activation mở.

#### T79H1 — Sửa vòng đời notebook sau lỗi startup (02/10/2026)

Phạm vi: giữ GPU/source cell của người thực hiện; một bước nhập và kiểm token;
chặn start trùng/cổng bận; log startup riêng; chờ authenticated readiness có
deadline và kiểm process exit trước smoke; stop opt-in, không tắt host khi Run all.
Không đổi weights/context/provider, mở tunnel hoặc gọi inference trong test.

Thứ tự: test tái hiện RED → sửa notebook GREEN → full pytest/lint và kiểm syntax
cell → cập nhật runbook/todo. Acceptance offline không đóng T79 live activation.
Verification tập trung:
`uv run --locked --offline pytest packages/rag_engine/tests/serving/test_colab_notebook.py -q --basetemp=tmp/t79h1-notebook -p no:cacheprovider`.

Hoàn tất offline: RED 20 failure; GREEN 28 notebook tests (gồm Run all từ token
đến stop qua fake process/HTTP); full **826 PASS** (75,11s, một dependency warning).
Ruff notebook + packages/apps PASS; notebook format/syntax/clean outputs PASS;
strict mypy Python 3.12 PASS 157 source file. Bản cuối full suite dùng
`--basetemp=tmp/t79h1-full-final`. Giữ T79 live activation mở, không chạy GPU/network.

```powershell
uv run --locked --offline pytest -q --basetemp=tmp/t79-full-final -p no:cacheprovider
uv run --locked --offline ruff check packages apps/api apps/llm_host
uv run --locked --offline mypy --python-version 3.12 packages/data_pipeline/src packages/rag_engine/src packages/eval_harness/src packages/query_api/src apps/llm_host
```

Đọc [runbook](colab-qwen-query-time.md) cho notebook và smoke
có opt-in; test offline không gọi mạng. Không đánh dấu T79 hoàn tất khi chưa có
L4 pilot/transport/quality gate. Verification offline: **798 test PASS** (một
dependency warning), Ruff PASS, strict mypy PASS **157 source file**;
notebook syntax kiểm riêng, không chạy weights/GPU.

