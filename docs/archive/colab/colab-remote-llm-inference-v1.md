> HISTORICAL / RETIRED 2026-10-03. Không còn áp dụng; xem [archive README](README.md).

# Remote LLM inference trên Colab — contract v1

**Profile hiện hành T79H6 / ADR-0049:** BF16 default, GPU preflight trước loading;
FP16 chỉ override explicit. Supersede precision ADR-0048; GPU
L4 default hoặc A100 explicit theo người thực hiện. SDPA và bounded forward
prefill 2048, incremental cache + token cuối cho generate; không cắt prompt.
Generic chunked generate của Transformers 5.18 chưa dùng vì Qwen position IDs 3D.
Client read timeout 240s, host deadline 180s, override rõ; source ZIP working tree
có manifest. Read 180s dưới đây là pilot lịch sử; profile hiện hành dùng 240s.
Full 256K VRAM/latency BF16 và clean Colab dependencies vẫn cần live verification.

Ngày: 03/10/2026. **ACCEPTED / IMPLEMENTED_OFFLINE**, thuộc T79.
User đã duyệt Qwen query-time, DeepSeek xây dữ liệu và LLM-as-a-judge offline.
Client/factory, wiring và host/notebook đã có code; chưa có paired full-flow live.
T79H3: người thực hiện đã báo JSON smoke Colab thành công; thêm kết nối ngrok
cho demo tương tác opt-in theo [ADR-0046](../../decisions/0046-colab-interactive-demo-https.md).
Không có kết quả HTTPS/full-flow độc lập; không đóng gate quality/latency.
Phụ thuộc [Specification chính](../../specs/adaptive-legal-tree-graph-rag-spec.md),
ADR-0043/0044 và [ADR-0045](../../decisions/0045-colab-remote-inference-query-time.md).

## 1. Mục tiêu và phạm vi

Máy người dùng thực hiện retrieval và workflow; Colab nạp model một lần trong
phiên GPU, nhận messages chứa question/context/evidence khi cần và trả output.
Đây vẫn là giao tiếp HTTP/API tới **model tự host**, không phải API LLM thương mại.
Không chạy answer LLM trên RTX 2050, không chuyển corpus/index lên Colab.

Phạm vi đã chốt là toàn bộ LLM **query-time**: clarification, router, planner
BookRAG, generator, semantic verifier và các lượt repair có giới hạn. Khi chọn
remote, các vai trò này không cần key DeepSeek/FPT và không gọi nhà cung cấp đó.
LLM judge và extraction/review xây dữ liệu **giữ DeepSeek chính thức** theo yêu cầu
user; QLoRA offline giữ riêng. Chúng không chạy trong lượt chat.
PDF→Tree VLM/audit lịch sử không phải query-time và không được gọi/migrate trong
T79; không suy từ provider policy này rằng đã tái xây corpus hoặc đổi VLM loader.
Không xóa client lịch sử đang có consumer offline chỉ để thay query-time.

Không thêm thuật toán decoding nghiên cứu, thay retriever, sửa gold, tái xây
Tree/Graph/Mapping hoặc embedding lại dữ liệu trong migration này.

## 2. Audit trước migration (lịch sử) và thay đổi đã triển khai

Bảng dưới lưu hiện trạng trước T79, không mô tả runtime hiện hành. Nay runtime
và CLI dùng `providers/query_factory.py`, planner/repair tiếng Việt và remote client;
host nằm ở `serving/`. Offline DeepSeek client không đổi. API health `CONFIGURED`
vẫn chỉ chứng minh cấu hình; CLI smoke bổ sung authenticated `/health` probe.

| Điểm gọi | Hiện tại | Thay đổi đề xuất |
| --- | --- | --- |
| `workflow/runtime.py` | Khởi tạo DeepSeek decision/deep và FPT planner trực tiếp | Factory chọn rõ provider cho tất cả vai trò query-time |
| `providers/workflow.py` | `AsyncJsonChatProvider.complete_json(messages) -> str` | Giữ seam này; adapter remote trả JSON string hợp contract |
| `providers/chat.py` | Khóa host `api.deepseek.com`, model `deepseek-flash` | Không sửa thành client đa host; thêm client remote riêng |
| `retrieval/bookrag/planner.py` | FPT planner; prompt/repair tiếng Anh; output `RetrievalPlan` | Remote planner, prompt tiếng Việt, giữ schema/repair hữu hạn |
| `workflow/grounded.py`, `verification.py` | Sinh/kiểm tra/repair qua provider workflow | Giữ schema, grounding và fail-closed; chỉ thay inference |
| `cli/workflow_commands.py` | Một số lệnh live khởi tạo DeepSeek trực tiếp | Dùng cùng factory; giữ live opt-in |
| `apps/api/main.py`, `edu_law_api/app.py` | Local API/SSE; health phân biệt cấu hình/runtime | Giữ frontend/local API; bổ sung readiness remote có timeout |

Không thể chỉ sửa base URL: client hiện tại chủ động từ chối host/model khác.
Budget hiện có 8.192/65.536 output token không phải budget hợp lệ mặc định của
model mới. `bookrag-v1.yaml.contextBytes=36000` là byte UTF-8 và encoder 2.048 là
giới hạn embedding, **không phải context window của answer LLM**.

## 3. Flow đích

```text
Web → local API → scope/clarification (LLM cần thiết → Colab)
               → LLM router trên Colab
                 ├─ HYBRID_RAG → local dense AITeamVN + BM25 + RRF
                 ├─ HIERARCHICAL_RAG
                 │   → planner trên Colab → local BookRAG graph/tree retrieval
                 └─ GENERAL_LLM → local từ chối khéo, không sinh ngoài phạm vi
Selected evidence + question + prompt tiếng Việt → generator trên Colab
  → local schema/citation/số học + semantic verifier trên Colab
  → bounded repair nếu cần → local verified answer → Web
```

Router chọn theo phụ thuộc giữa căn cứ (ADR-0044), không theo số văn bản hoặc
độ dài câu. Requested document scope không bị model mới tự thu hẹp. Giữ escalation
Hybrid → Hierarchy một lần đúng điều kiện hiện hành; không chạy BOTH thường trực.
Question + retrieval là payload bước generation, **không có nghĩa cả workflow
chỉ gọi model một lần**. Planner và router chạy trước khi có final evidence.

Corpus ba logical document, citation scan canonical, pinned AITeamVN,
Hybrid index và BookRAG bundle giữ nguyên hash. Tuy nhiên đổi model planner có thể
đổi subqueries/entities và kết quả retrieval: phải đo lại, không suy ra parity từ
việc giữ nguyên vector index.

## 4. Model và GPU mục tiêu đã chọn; host cần preflight

Người dùng xác nhận **`Qwen/Qwen3.5-4B`** ngày 02/10/2026. Đây là model mục tiêu
của T79, chưa được tải/kích hoạt trong lượt triển khai này. Revision weights/tokenizer
đã pin `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, không dùng `main` trôi nổi.
Người dùng xác nhận **Colab Pro + NVIDIA L4**, mô tả VRAM khoảng 25 GB.
[Thông số NVIDIA](https://www.nvidia.com/en-us/data-center/l4/) ghi L4 24 GB;
notebook sẽ ghi total/free VRAM thực tế bằng CUDA thay vì hardcode số đã làm tròn.
Đây là GPU mục tiêu do người dùng cung cấp, chưa được probe trong phiên hiện tại.
Preflight phải xác minh GPU/VRAM và capabilities; không tự fallback T4/CPU hoặc
đổi quantization khi scheduler cấp phần cứng khác. Context, thinking profiles và
transport vẫn cần kiểm chứng/duyệt, không suy ra từ tên gói Colab.

Đã đối chiếu [model card chính thức](https://huggingface.co/Qwen/Qwen3.5-4B) và
[config](https://huggingface.co/Qwen/Qwen3.5-4B/raw/main/config.json): checkpoint
có vision encoder, architecture `Qwen3_5ForConditionalGeneration`, license
Apache-2.0; T79 chỉ dùng **text input**, không mở rộng đề tài sang image/video.
Loader và engine phải thực sự hỗ trợ Qwen3.5; không sao chép loader Qwen3 cũ hoặc
pin dựa riêng vào trường `transformers_version` trong config. Môi trường host
riêng phải kiểm chứng version/commit hỗ trợ architecture rồi khóa dependencies.

Context native được model card công bố là 262.144 token, mở rộng cần cấu hình
riêng. Đây không phải cam kết Colab chạy được context đó; pilot không bật YaRN
hay cấu hình 1M mặc định. Budget prompt/output dựa tokenizer và VRAM đo được.

Qwen3.5 mặc định thinking; tài liệu có `chat_template_kwargs.enable_thinking=False`
để tắt trên server hỗ trợ. Đề xuất router/clarification/planner dùng non-thinking;
generation/verifier thử profile non-thinking và thinking hữu hạn trên development
trước khi chọn policy. Khi bật thinking, parser phải tách final content khỏi
reasoning, không dùng regex xóa tùy tiện hoặc đưa thinking vào JSON/history/UI.
Test cần bao gồm output thiếu final JSON hoặc kết thúc giữa thinking.

Giữ yêu cầu dự án temperature=0/greedy. Model card khuyến nghị sampling khác 0
theo từng tác vụ, **không tuyên bố Qwen khuyến nghị greedy**. Chất lượng/repetition
của profile greedy phải đo; không tự đổi temperature nếu chưa được duyệt và không
coi deterministic decoding là bảo đảm độ chính xác pháp lý.

Đề xuất **Transformers + host FastAPI mỏng** cho pilot nếu người dùng muốn giữ
quyền kiểm soát tokenizer/chat template/generation. vLLM là lựa chọn thay thế nếu
checkpoint/GPU hỗ trợ và ưu tiên serving/structured output; chỉ chọn một engine
sau preflight. Transformers không tự bảo đảm JSON hợp schema: phải kiểm tra
khả năng constrained output hoặc JSON validation/repair và báo lỗi khi thất bại.

Pin phiên bản host riêng, không nâng Torch/CUDA trong môi trường retrieval local.
Mặc định không bật `trust_remote_code`; checkpoint cần custom code phải được
review/duyệt trước. Với L4 mục tiêu, ưu tiên pilot **BF16 nếu preflight hỗ trợ**,
FP16 là phương án tương thích cần kiểm chứng; một model resident, concurrency=1.
Đây là thứ tự thử nghiệm, không cam kết fit mọi context trên L4. Quantization
4-bit chỉ bật nếu cần và đã đo chất lượng/VRAM;
không giả định luôn tốt hơn FP16/BF16 hay luôn chạy được trên GPU được cấp.

Theo [Colab FAQ](https://research.google.com/colaboratory/faq.html), GPU và vòng
đời runtime không được bảo đảm; managed runtime có giới hạn về web service và
một số hình thức truy cập ngoài notebook. Paid plan không tự xóa tất cả quy tắc.
**Gate bắt buộc:** xác minh hình thức remote inference cụ thể phù hợp điều kiện
sử dụng trước khi mở endpoint/tunnel. ADR-0046 chọn ngrok chỉ cho demo tương tác,
default-off và người thực hiện xác nhận policy/privacy/capture trước khi bật;
không suy ra mọi tunnel đều được Colab cho phép, không hứa host 24/7. Nếu
không phù hợp, báo lại để chọn notebook-driven batch experiment hoặc GPU host
khác; không vượt hạn chế bằng đổi tài khoản hay proxy. Phương án khác cần duyệt.

Nguồn kỹ thuật: [Transformers generation](https://huggingface.co/docs/transformers/main/en/generation_strategies),
[vLLM serving](https://docs.vllm.ai/en/latest/serving/online_serving/),
[vLLM structured outputs](https://docs.vllm.ai/en/latest/features/structured_outputs/).
Khi triển khai phải đối chiếu bản tài liệu đúng phiên bản đã pin.

## 5. Contract inference đã có code; kiểm chứng GPU còn mở

- `POST /v1/chat/completions`: tập con OpenAI-compatible; messages role/content,
  model allowlist, temperature, max output tokens, JSON response mode và request ID.
  Không nhận đường dẫn model, URL tùy ý, tools hoặc câu lệnh từ request.
  Host yêu cầu `model_revision` đúng revision đã pin, `temperature=0`,
  `stream=false`; không phải drop-in server cho mọi OpenAI SDK. Body tối đa 2 MB,
  1–64 messages, output 128–32.768 token; localhost HTTP phải opt-in.
- Response có `choices[0].message.content` là JSON string, `finish_reason`, usage,
  request ID; telemetry tách queue/prefill/decode nếu engine cung cấp. Usage không
  đo được ghi null, không bịa số; không trả raw logits hoặc chain-of-thought mặc định.
- Endpoint health/capabilities có auth: model/revision, tokenizer revision,
  template hash, engine version, context/output limit, decoding capabilities,
  readiness/queue. Không chứa credential hoặc nội dung câu hỏi.
- Local adapter xác minh envelope/JSON; từng vai trò vẫn kiểm schema Pydantic.
  Stop do hết token, JSON sai, thiếu trường hoặc citation giả không được nhận
  như câu trả lời hoàn chỉnh. JSON mode không bảo đảm đúng pháp lý.

Implementation pilot: Transformers 5.18.0/BF16/L4, một resident checkpoint;
decision/planner output 1.024, fast 8.192, deep 16.384 token. Mặc định mọi role
non-thinking; deep thinking opt-in bằng `REMOTE_LLM_DEEP_THINKING=1` cho ablation.
Theo ADR-0047, host context mặc định 262.144 token, bằng native checkpoint;
pilot 32.768 cũ đã gây CONTEXT_LIMIT trên full workflow. Override rõ trong
8.192–262.144 được giữ. Đây là trần logic **chưa profiling full 256K trên L4**,
không phải cam kết fit VRAM. Health trả active/native context riêng; gate prompt
sau template + toàn output reserve vẫn strict, không cắt input/output tự động.
HTTP 422 CONTEXT_LIMIT chuyển thành PROVIDER_CONTEXT_LIMIT, không phải abstention
pháp lý hay lỗi transport chung. Lỗi body chỉ đọc tối đa 4 KiB và không echo.
Queue tối đa một active + hai chờ, lock wait 15s, decode deadline 180s;
client connect 10s/read 180s, readiness 5s. Không retry generation tự động.
Per-request timeout không thay tổng workflow deadline; cancellation/in-flight
dedup/restart recovery và telemetry queue/prefill/decode còn acceptance T79F/G.

Giữ `AsyncJsonChatProvider` hiện có trong lát đầu. Nếu cần truyền JSON Schema
khác nhau theo vai trò, mở rộng capability rõ ràng với test tương thích; không
âm thầm đổi protocol của mọi consumer hoặc giả rằng host tự biết schema prompt.

Profile riêng cho decision/router/planner, generation và verification/repair;
cùng một checkpoint nạp một lần. Temperature=0; Transformers ánh xạ greedy
`do_sample=False`, `num_beams=1` thay vì sampling temperature=0 không hợp lệ.
Không tự gửi `reasoning_effort=high` hoặc `enable_thinking` nếu model không hỗ trợ.
Thinking mode/output reserve phải được version và đo; tham số không hỗ trợ bị
từ chối, không silently ignored. Greedy không bảo đảm kết quả bitwise đồng nhất
giữa mọi GPU hoặc câu trả lời pháp lý luôn đúng.

## 6. Context, lỗi và vận hành

Đếm **toàn bộ messages sau chat template** bằng tokenizer của model host, cộng
output reserve (kể cả reasoning nếu có), so với model context và budget GPU đã
profiling. Không dùng số ký tự/byte thay token. Server kiểm trước generate; local
preflight có thể dùng endpoint count-token riêng nếu cần, không tải answer weights.

Giữ nhóm điều khoản/điều kiện/ngoại lệ khi chọn evidence. Nếu không fit, ghi lỗi
context có thông tin để chọn cấu hình/model hoặc thiết kế evidence selection
được kiểm thử riêng; không cắt chữ âm thầm, không tự giảm quality gate. Không biến
OOM/context/provider failure thành `INSUFFICIENT_EVIDENCE` hay “corpus không đủ”.

Ban đầu một GPU worker, concurrency=1, bounded queue; không song song nạp nhiều
copy weights cho router/generator/verifier. Timeout phân biệt connect/queue/decode
và giới hạn tổng workflow. Không retry generation vô điều kiện sau timeout vì
server có thể vẫn chạy; request ID + dedup in-flight có giới hạn/cancellation.
Colab restart, disconnect, auth failure, busy và OOM phải có lỗi miền riêng,
sanitized, map sang lỗi dịch vụ của local API, không đánh mất trace vai trò.

Frontend vẫn gọi local backend, không biết URL/token Colab. SSE tiếp tục báo
stage và chỉ trả answer đã qua gate; không stream raw draft chưa kiểm chứng ra UI.
Health hiện tại chỉ `CONFIGURED` không chứng minh Colab còn sống: bổ sung bounded
readiness probe/diagnostic mà không đổi public schema tùy tiện. Startup network
behavior phải có test và timeout; không treo startup khi notebook đã tắt.

## 7. Bảo mật và khả năng tái lập

HTTPS endpoint đã duyệt, bearer token tự quản lý; không phải key nhà cung cấp LLM.
Token lưu trong Colab secrets/environment và cấu hình local, không commit/notebook
output/frontend/log. Không tự đọc hoặc sửa `.env` trong bước planning. Không
follow redirect mang Authorization; validate host và endpoint từ trusted config,
không từ question/evidence. Loopback development exception phải được quy định riêng.

Giới hạn body/messages/output/queue; không cache dài hạn câu hỏi nhạy cảm mặc định.
PDF/evidence/output model là dữ liệu không tin cậy; host không được execute tool,
filesystem command hoặc thay workflow. Tắt endpoint/thu hồi token sau phiên.

Manifest mỗi lần chạy ghi code SHA, model/tokenizer revision, template/prompt hash,
engine/dependency versions, GPU/dtype/quantization, context/profile, corpus/index
hash và dataset review status. Output ở vị trí report/tmp được định trong task,
không vào nguồn bất biến. Không ghi token/secret trong manifest.

## 8. Nơi đặt code đã triển khai

Host dùng capability `serving/` trong rag_engine vì chia sẻ provider contracts;
không cần package rỗng/duplicate contracts. Dependency GPU tách môi trường Colab.

- Remote client/settings/factory: `packages/rag_engine/src/edu_law_rag/providers/`;
  test HTTP mock trong `packages/rag_engine/tests/`.
- Wiring runtime/CLI và planner: module hiện có, không copy business logic.
- Host: `packages/rag_engine/src/edu_law_rag/serving/` + tests phản chiếu;
  app mỏng `apps/llm_host/`; direct-version pins `configs/llm/colab-requirements.txt`.
  Full transitive dependency lock và cài sạch Colab chưa được kiểm chứng.
- Notebook Colab mỏng: `notebooks/colab-llm-host.ipynb`, chỉ setup pinned code,
  secrets, preflight, start/stop; không chứa bản sao router/generator/retrieval.
- HTTPS demo: `serving/demo_connection.py`, lifecycle listener sở hữu/health/auth,
  SDK lazy import; `configs/llm/colab-demo-transport-requirements.txt` riêng, pin
  wheel/hash ngrok 1.7.0 Linux x86_64/Python 3.12+, không đổi uv/Torch. Start có
  deadline 30s, close 10s, HTTP probe 5s/read và 8s tổng mỗi GET. URL chỉ trả sau
  anonymous 401/authenticated READY đúng model/revision. Không inference/retry.
  Timeout chưa đóng được giữ owner, không thay bằng listener khác. SDK/provider
  vẫn có thể quan sát traffic; người thực hiện phải tắt capture ngoài code.
- Config/runbook trong `configs/` và `docs/operations/` khi có contract thật.
  Repository-layout/README đã đồng bộ; [runbook](colab-qwen-query-time.md)
  ghi lệnh verification và phần activation chưa đạt gate.

## 9. Acceptance và đánh giá

1. Offline contract/dispatch tests: remote mode chạy đủ vai trò mà không có key
   DeepSeek/FPT; zero vendor calls qua mock; thiếu cấu hình fail trước network.
   Invalid JSON/truncation/auth/timeout/OOM/context/busy không thành legal abstention;
   không hạ citation/arithmetic gate và giữ scope/canonical provenance.
2. Live pilot có opt-in sau gate model/GPU/transport: cả Hybrid và Hierarchy,
   router/planner/generator/verifier/repair; disconnect/restart/recovery có trace.
   Model readiness không chỉ dựa trên health “cấu hình hợp lệ”.
3. Development evaluation có paired inputs: fixed evidence để tách generation
   khỏi retrieval; full flow để đo planner mới. Router confusion/Macro-F1,
   retrieval required-group recall/final-context coverage, JSON validity,
   Citation/Reasoning/Conclusion, repair/fallback/abstention và latency p50/p95
   từng stage, queue/network, tokens/s, peak VRAM. Warm/cold tách riêng.

Không tune bằng gold held-out; không coi fake-provider tests hoặc model tự kiểm
là human-approved legal correctness. Judge offline không tự chuyển sang cùng
model sinh đáp án rồi báo như đánh giá độc lập. Nếu dùng judge hiện hành thì vẫn
có API thương mại ở **job đánh giá riêng**, cần opt-in; nếu yêu cầu zero commercial
API cho cả nghiên cứu phải chọn cách đánh giá khác trước khi chạy.

Ngưỡng non-inferiority chất lượng và latency mục tiêu phải chốt trước pilot dựa
baseline/review, không tự đặt số thuận lợi sau khi thấy kết quả. Fail-closed là
điều kiện bắt buộc, không bỏ verifier để làm demo nhanh. Không hứa model nhỏ sẽ
nhanh hoặc đúng hơn DeepSeek khi chưa đo.

Implementation theo T79 trong [plan](../../../tasks/plan.md) / [todo](../../../tasks/todo.md).
