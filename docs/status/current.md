# Trạng thái hiện tại

## 02/10/2026 — T79: Qwen query-time đã wiring; chờ Colab live pilot

Người thực hiện chốt Qwen3.5-4B trên Colab Pro/L4 cho toàn bộ LLM query-time;
DeepSeek giữ ở data-building/extraction/review và LLM-as-a-judge offline.
[ADR-0045](../decisions/0045-colab-remote-inference-query-time.md) ACCEPTED cho code;
[contract](../specs/colab-remote-llm-inference-v1.md) và
[runbook](../operations/colab-qwen-query-time.md) phân biệt implementation/live gates.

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

## 02/10/2026 — T78I: router theo phụ thuộc căn cứ, không làm mất requested scope

Prompt router tiếng Việt phân biệt tra cứu độc lập/đối chiếu trực tiếp với
multi-hop theo quan hệ giữa căn cứ; không ép Hierarchy vì số văn bản, tình
huống cá nhân hoặc phép tính đơn giản. Giữ temperature=0/non-thinking, JSON
schema, threshold/fallback và cả hai retriever như T78.
Scope parser giữ document được yêu cầu dù có cohort/context; không trộn năm
nhập học vào năm quy chế và không thu hẹp ở lượt phân tích normalized context.
ADR-0044/Spec v0.21.0/README/plan/todo đã đồng bộ, policy cũ được chỉ rõ historical.

Verification: RED 10 failure trước fix; GREEN focused/integration; full **745
tests PASS**, một dependency warning đã có; Ruff PASS, strict mypy PASS 150
source file. Không gọi API thật, đọc `.env`, tune gold hay đổi data/model.
T78I complete ở phạm vi implementation/offline; T78G live-router acceptance/
rerank và T78H cleanup vẫn mở. Chưa công bố router Macro-F1 hoặc answer accuracy.
Xem [biên bản T78I](../operations/router-scope-refinement-20261002.md).

## 02/10/2026 — T78 đã khôi phục core Adaptive hai nhánh

Người thực hiện xác nhận lại: Adaptive RAG phải có **LLM router chọn Hybrid
hoặc Hierarchy**, BookRAG là implementation nhánh Hierarchy. Audit xác nhận bản
runtime theo ADR-0042 đã rút Hybrid khỏi online và ép mọi grounded sang BookRAG.
Runtime hiện có Hybrid dense/BM25/RRF và Hierarchy/BookRAG dùng chung pinned
AITeamVN encoder/lock. LLM router không còn multi-document bypass hoặc coercion
mọi grounded output. Hybrid thiếu document coverage/evidence nâng một lần có
trace; semantic/provider failure không bị đồng nhất với retrieval gap.
ADR-0043/Intent/Spec/README đã đồng bộ. Source viewer hỗ trợ Điều aggregate;
verifier primary citation dùng selected text, descendant citation dùng node excerpt.

Verification core: 733 Python test PASS (1 dependency deprecation warning), Ruff
PASS, strict mypy PASS 150 source file; web 7 unit/12 browser test và lint/type/
build PASS. Startup với artifact thật và Hybrid smoke PASS: top 3 Điều 28/2010,
20/2014, 21/2022. Startup kiểm 164 payload theo canonical content; bundle PASS.
Không gọi LLM thật hoặc xóa data/model. G live-router acceptance/rerank ablation
và H cleanup lịch sử còn mở, không coi fake-provider test là độ chính xác router
thật. Xem [T78 verification](../operations/adaptive-hybrid-restoration-20261002.md).

## Prototype GitHub v0.1.0 — đã phát hành 01/10/2026

T77 chuẩn hóa Git ignore, README/API docs và cách phân phối dữ liệu qua release
asset. Corpus, model và nguồn nghiên cứu giữ nguyên. Cache cũ, scratch scripts
và Java modernization hook không dùng đã chuyển vào
`tmp/release-v0.1.0/cleanup-backup/`, có thể phục hồi.

Verification workspace: 718 Python test, Ruff PASS, strict mypy Python 3.12
PASS trên 147 source file; web 7 unit test, 12 browser test, lint/typecheck/build
PASS. Hai lỗi E2E là locator không exact và fixture một document thiếu scope;
đã sửa test, không thay quality gate runtime. Bản export sạch + release assets
cũng đạt 718 test và bookrag-verify; dependency dùng môi trường uv đã khóa hiện
hành, import source từ export. T77 hoàn tất: main đã push và tag `v0.1.0`
trỏ tới `bd5bedc20a3cc5e5fb392be44ee3cb7f548104cb`. Hai ZIP runtime/regression
và `SHA256SUMS.txt` đã upload, xác minh size/digest phía GitHub.
[Bản phát hành prototype](https://github.com/DangShark/edu-law-chatbot/releases/tag/v0.1.0)
được gắn prerelease, không phải chứng nhận production hay kết quả held-out.

## Cập nhật 01/10/2026 — T76 / ADR-0042

BookRAG bundle full corpus đã import; AITeamVN 2.048, model pinned local.
Grounded runtime đã thay Hybrid/v4.2 bằng một BookRAG retriever; không còn BOTH
hay chọn lại 4/12 evidence. Baseline cũ chuyển sang evaluation offline.
1.513 tree node/provenance khớp; 3.667 graph node, 2.726 semantic edge.
Port giữ final visible context của 69/69 development cases và 57 complete;
workflow document-scope diagnostic đạt 59 complete, quote recall 91,2871%.
Các số này không phải human-reviewed held-out; gate M9 vẫn là nghiên cứu bổ sung.
Verification: 633 full tests, focused cuối 22, Ruff và strict mypy PASS;
API READY, hai live answers qua verifier, 7/7 citation mở đúng trang.
Live cross-document workflow mất 175,188 s, phần retrieval 2,179 s; bottleneck
là LLM verifier thinking. Verification/live smoke được ghi tại
[báo cáo vận hành](../operations/bookrag-integration-20261001.md).


Cập nhật: 2026-09-30.

## T75 — Chuyển dense embedding sang AITeamVN/Vietnamese_Embedding (hoàn tất)

Runtime và mọi consumer dense mới đã chuyển sang
`AITeamVN/Vietnamese_Embedding` revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`: 1.024 chiều,
L2-normalized, không query/passage prefix và `max_seq_length=2048`.
Main Adaptive Hybrid/Hierarchical dùng `standard-v1-3`; evaluation pilot và
Gradient ER v5 mới dùng cùng contract. Standard baseline dựng 512 vector
trên nguyên corpus fingerprint `9bc526a3…`; Hybrid rebuild BM25 binding với
chunk digest `339d441e…`. KG-RAG thuần graph không có embedding nên không đổi.

Main Qdrant index có 164 Article point. Smoke “điểm nào được học cải
thiện?” trả đúng top 3 Điều 21/2022, Điều 20/2014 và Điều
28/2010 ở main, Standard và Hybrid baseline. Manifest SHA-256 lần lượt:
main `5969a5b7…`, Standard `050725f2…`, Hybrid BM25 `f787fefc…`.

Verification offline: main 693 test pass (một warning dependency), Standard 35,
Hybrid 21, Graph 67; main Ruff/mypy 129 source file pass; Ruff 0.12.12 của ba
baseline pass. Không gọi DeepSeek, không đọc `.env`, không sửa corpus/gold
hoặc Graph đã publish. Ba cache `bqbbao6/vietnamese-legal-embedding` và
một cache AITeamVN tải hỏng đã xóa vĩnh viễn, giải phóng xấp xỉ
6,07 GiB; model AITeamVN hợp lệ và reranker vẫn còn. Gradient cache
contract được version theo hash để không xung đột config bất biến cũ.
Xem ADR-0041.

## T73 — Sửa retrieval Tree–Graph v4.2 sau review BookRAG (hoàn tất)

Resolver chặn alias khớp bên trong từ và yêu cầu ngữ cảnh cho ký hiệu/locator
ngắn; scope document được áp dụng trước seed/traversal/mapping/RRF quota và
ambiguity. Seed mapping giữ relevance của source, bỏ DOCUMENT; neighbor ưu tiên
relevance câu hỏi. Runtime expansion tính quota trên Article mới sau
projection/filter/dedup, ưu tiên approved reference và sibling gần nguồn;
trace giữ provenance raw node. API raw Tree mặc định vẫn giữ schema cũ. ADR-0040.

Verification offline: focused 56 pass, full 691 pass (một warning dependency
Starlette/httpx), Ruff pass, mypy 129 source files pass. Hash artifact v4.2,
config và input/index manifest pilot không đổi; hai lần chạy candidate có cùng
result signature. Paired development 16 câu Recall@5 giữ 1.0; relevance MRR
0.6354 → 0.6250, context MRR 0.4125 → 0.4208. Không coi là tăng answer accuracy.

Probe 40 câu với text retriever rỗng: inside-word alias seeds 73 → 0, nhưng
traversal vẫn truncated 31/40; câu diễn đạt "nợ môn/nhận bằng" vẫn không có
graph-only evidence. Đây là giới hạn diagnostic, chưa chạy lại answer/judge live.
Fresh quality audit PASS chỉ xác nhận kiểm tra kỹ thuật. Chi tiết trước/sau:
`tmp/bookrag-v4-2-review/t73-verification.md`. Không xây lại graph hay thêm cạnh.

## T72 — Hybrid route và sửa sai lệch quality-check (hoàn tất)

Adaptive workflow nay công bố `HYBRID_RAG`/`HYBRID_ONLY` cho nhánh thực tế dùng
Dense + BM25 + weighted RRF. Payload lịch sử `STANDARD_*` vẫn đọc được nhưng được
serialize thành tên mới; benchmark/report/manifest cũ không bị sửa hash.

Focus chỉ xét evidence đứng đầu từng văn bản và không còn làm mất context khác.
Citation judge chấp nhận provenance node con trong aggregate `coveredNodeIds`;
entailment vẫn chấm độc lập. Grounded generator retry một lần với JSON/schema lỗi
và error response giữ trace route/evidence. Retrieval report giữ Recall@5, đồng
thời thêm `finalContextRecall` để quan sát coverage context thực tế. Xem ADR-0039.

Verification offline: focused workflow/eval/API 218 pass; full repo 665 pass
(một warning dependency Starlette/httpx); Ruff pass; mypy 111 source files pass;
web 7 test, TypeScript, ESLint và Next production build đều pass. Không gọi API
DeepSeek live, không sửa corpus, Tree, Graph, mapping, index hoặc gold candidate.

## T71 — Evidence selection và reasoning thích nghi (hoàn tất)

Runtime không còn đồng nhất candidate retrieval với context gửi LLM. Retrieval vẫn
giữ pool rộng của T70 để bảo toàn recall, sau đó `evidence_selection.py` chọn theo
từng document bắt buộc: mặc định 4 evidence/document cho câu trực tiếp và 12 cho
câu nhiều vế, phép tính, ngoại lệ, so sánh/liệt kê hoặc route rủi ro. Thiếu coverage
thì fail closed. Focus chỉ chạy trong selected context; candidate pool vẫn nằm trong
audit. Không có question/case/node/Điều/đáp án benchmark trong policy.

Clarification/Router và fast Generator/Verifier dùng DeepSeek non-thinking ở
`temperature=0`; deep path giữ thinking `high`. Nếu fast path không qua verifier,
workflow tự mở rộng context và dùng deep provider cho tối đa hai repair. Verifier
deterministic/semantic/holistic vẫn giữ nguyên; không tắt quality gate để lấy tốc độ.
Trace/API/web nay tách số candidate/selected/cited evidence, hiển thị FAST/DEEP/
FAST_TO_DEEP, latency từng stage, số provider call và token usage nếu API cung cấp.
Telemetry không lưu prompt, response, chain-of-thought hoặc secret. Xem
[ADR-0037](../decisions/0037-chon-evidence-va-suy-luan-thich-nghi.md).

Live ba lượt cho “điểm nào được học cải thiện?” đều `ANSWER`/`PASS`, trả đúng ba
quy chế và ba citation: 101 candidate → 3 selected → 3 cited, `FAST`, 3 provider
call, 9.093 token; wall time 3,85 s, 4,28 s và 3,59 s. Retrieval khoảng 1,0–1,16 s,
generation 1,26–1,55 s, verification 1,25–1,50 s. Câu so sánh/liệt kê ba quy chế
từng lỗi trước đây đi `DEEP`: 118 candidate → 36 selected → 12 cited, repair một
lượt rồi `PASS`; 205,11 s và 416.937 token. Kết quả này xác nhận chính sách chỉ
dùng thinking cao cho câu khó, đồng thời cho thấy deep path vẫn là điểm cần tiếp
tục đo trên benchmark; các smoke không phải SLA hay phép đo chất lượng toàn tập.

Verification: focused workflow/provider/API 184 pass; full repo 650 pass (một
warning dependency Starlette/httpx); Ruff pass; mypy 99 source files pass; web
7 test, TypeScript, ESLint và Next production build đều pass. API đã được khởi
động lại với code mới và health `READY`. Không sửa corpus, Tree, Graph, mapping,
index hoặc benchmark.

## T70 — Evidence-first và kiểm chứng phản biện (hoàn tất)

Scope parser nay nhận đủ danh sách năm, viết tắt quy chế và số quyết định. Câu hỏi
đa văn bản chạy Standard + Hierarchical độc lập cho từng document với candidate
limit 100; evidence được nhóm theo document/relevance. Focus chỉ thay parent bằng
clause chính xác và đưa lên đầu, không còn xóa candidate khác hoặc biến top-5
evaluation thành trần context runtime.

Generator lập bảng sự kiện nội bộ theo từng văn bản và rà câu hỏi liệt kê. Verifier
giữ kiểm support claim/citation, đồng thời thêm lượt audit phản biện theo từng
evidence để bắt bỏ sót, mâu thuẫn và sai phạm vi. Evidence ID bị bỏ sót đi thẳng
vào feedback; workflow cho tối đa hai repair, mỗi bản đều phải kiểm lại và vẫn
fail closed. Clarification/Router dùng DeepSeek non-thinking 8.192 token;
Generator/Verifier dùng thinking `high` 65.536 token. Request vẫn gửi
`temperature=0`, nhưng theo tài liệu DeepSeek tham số này không có hiệu lực trong
thinking mode. Xem [ADR-0036](../decisions/0036-evidence-first-va-thinking-cho-suy-luan-phap-ly.md).

Live đúng câu `pilot-008`: retrieval 118 evidence; draft đầu bị bác vì unsupported/
incomplete, repair cuối `PASS` và câu trả lời có đủ nhóm 2010/2014/2022, học phần
tự chọn tự do, kỹ năng bổ trợ còn bị loại ở 2022, thay đổi ngoại ngữ và loại đạt P
từ 5,0. Lượt thinking-high accuracy-first mất 277,08 giây trước khi tách provider
decision/reasoning; chưa coi đây là latency đạt mục tiêu và không hạ recall/verifier
để rút thời gian.

Verification: workflow/provider 161 pass; full repo 642 pass (một warning dependency
Starlette/httpx); Ruff pass; mypy 97 source files pass. Audit scope đủ 200/200;
`pilot-125` là mismatch duy nhất vì câu hỏi không nêu năm nhưng candidate metadata
ghi chỉ 2022, nên runtime đúng policy vẫn đối chiếu ba quy chế. Không sửa benchmark,
corpus, Tree, Graph, mapping hoặc index.

## T69 — Bảo toàn thứ hạng retrieval khi focus evidence (hoàn tất)

Đã sửa lỗi `focus_heading_clause_evidence` có thể dùng một cụm mô tả phạm vi chung
như “quy chế đào tạo” để nâng một candidate nằm ngoài top-5 lên trước evidence đúng.
Focus nay chỉ hoạt động trong năm evidence đã được retriever xếp hạng vào ngân sách
cuối, đồng thời bỏ các phrase chỉ gồm tín hiệu nhận diện quy chế, văn bản hoặc năm.
Đây là quy tắc tổng quát; code và test không chứa câu hỏi lỗi, Điều 42, node ID hay
đáp án 60%. Corpus, index, Tree, Graph và mapping không thay đổi.

Verification: evidence-focus 8 pass; toàn bộ workflow 122 pass; full repo 628 pass
(một warning dependency Starlette/httpx); Ruff pass; mypy 108 source files pass.
Sau khi khởi động lại API, câu hỏi benchmark từng bị lỗi trả HTTP 200,
`ANSWER`/`STANDARD_RAG` trong 7,666 giây, trích `[E2]` từ Điều 42 trang 41; first và
final verifier đều `PASS`.

## T68 — DeepSeek‑V4.1‑Flash qua API chính thức (hoàn tất code/offline)

Toàn bộ LLM call hiện hành trong repo đã chuyển khỏi FPT Marketplace sang
`DeepSeekChatSettings`/`DeepSeekOpenAIChatClient` với
`DEEPSEEK_API_KEY`, base URL khóa `https://api.deepseek.com` và model API
`deepseek-flash`. Phạm vi gồm Adaptive query-time, Graph extraction/review và
LLM-as-a-judge. Không có fallback sang biến môi trường FPT.

Ở lát T68, request dùng non-stream, JSON mode, `thinking.type=disabled` và
`temperature=0`; ADR-0036/T70 đã thay riêng cấu hình query-time generator/verifier
bằng thinking `high`. Chỉ `finish_reason=stop` được nhận. Các config Graph hiện hành dùng
`DEEPSEEK_API`/`deepseek-flash`; contract vẫn đọc cặp provenance FPT cũ để giữ
khả năng kiểm artifact lịch sử, không phải đường gọi FPT.

Verification offline: provider slice 25 pass; full repo 626 pass (một warning
dependency Starlette/httpx), Ruff pass và mypy 108 source files pass. Ba baseline
Standard/Hybrid/Graph đạt 33/21/67 test. Chưa chạy live
DeepSeek vì secret trong `.env` do người vận hành quản lý và live call cần opt-in
riêng. Không sửa corpus, Tree, Graph, mapping, benchmark hoặc prompt nghiệp vụ.
Xem [ADR-0035](../decisions/0035-chuyen-sang-deepseek-v4-1-flash-chinh-thuc.md).

## T67 — Section câu hỏi và từ chối ngoài phạm vi (hoàn tất)

Route `GENERAL_LLM` được giữ để tương thích API nhưng nay trả lời từ chối cố định,
không gọi LLM, retrieval hoặc verifier; web gắn nhãn `NGOÀI PHẠM VI HỖ TRỢ`.
Grounded generator nhận `questionParts` và trả đúng section `Q1..Qn` với trạng
thái `ANSWERED`, `CONDITIONAL` hoặc `INSUFFICIENT_EVIDENCE`. Verifier kiểm khớp
section/claim, nhận toàn bộ question parts và cho phép giữ phần đã có căn cứ khi
một vế khác thực sự thiếu. Mọi section thiếu căn cứ vẫn map về public
`ABSTENTION`; public response union và một lượt repair không đổi.

Renderer chỉ gắn `[E#]` vào thân đáp án. Tên quy chế kèm năm được chuẩn hóa bằng
document ID khóa; citation card giữ Điều/Khoản/Điểm và trang PDF. Prompt không
chứa ví dụ hay rule riêng cho tình huống QH-2022. FPT DeepSeek-V4-Flash tiếp tục
`temperature=0`, output budget 8.192 token. Không sửa corpus, Tree, Graph, index
hoặc gold candidates. Xem [ADR-0034](../decisions/0034-section-cau-hoi-va-tu-choi-ngoai-pham-vi.md).

Verification offline: workflow/API 135 pass (một warning dependency), web unit
7 pass, ESLint và Next production build pass. Playwright E2E chưa chạy được vì
Next dev server của người dùng đang giữ lock; không dừng tiến trình đang dùng.
Smoke live FPT đã qua: provider JSON pass; fixture hai vế tổng quát sinh đúng
`ANSWERED` + `INSUFFICIENT_EVIDENCE`, một claim/một citation và verifier `PASS`
với model `DeepSeek-V4-Flash`, `temperature=0`. Full runtime thứ hai không được
khởi động vì Qdrant local đang được API hiện hành giữ lock.

## T66 — Prompt và căn cứ đọc được cho sinh viên (hoàn tất)

Đã viết lại năm system prompt tiếng Việt: phân biệt facts/nguồn luật, phạm vi
đối chiếu/tính áp dụng, suy luận có căn cứ/bịa thông tin, quyền đề nghị/tự động
được duyệt. Generator trả đúng trọng tâm và từng vế hỏi, không ép khung dài cho
câu đơn giản. Verifier nhận documentId trong citedSources và kiểm từng tiêu chí
supported/complete/applicable/granular, không đánh giá văn phong.

Repair nhận `previousClaims` để lỗi theo số claim có đối tượng sửa cụ thể.
Renderer của lát T66 từng gắn Điều/Khoản/Điểm trong thân đáp án; ADR-0034/T67 đã
thay phần trình bày này bằng nhãn `[E#]` ngắn và citation card. Không thêm lượt
LLM trình bày. Phép tính có nhãn lẫn trong văn xuôi bị
chặn và chuyển repair thay vì âm thầm bỏ qua bộ kiểm số học.

Verification: full repo 619 pass; sau bổ sung test/guard nhãn Quyết định ban hành,
lượt cuối workflow/API 128 pass. Ruff rag_engine/query_api pass; mypy 96 files
pass. Có một warning phụ thuộc Starlette/httpx, không phải failure.
Chín kiểm tra live FPT đúng kỳ vọng: ba câu với nguồn giả lập, một bản nháp sai
bị verifier bác, một repair sửa đúng, và bốn kiểm tra clarification/router/general.
Không dùng gold để sửa prompt; smoke không chứng minh tăng accuracy benchmark
hoặc latency end-to-end. Không kiểm browser trong lát này. API đang chạy cần
khởi động lại để nạp code. Xem [ADR-0033](../decisions/0033-prompt-va-can-cu-doc-duoc-cho-sinh-vien.md).

## T65A — Gỡ giới hạn local/OOM khỏi query-time FPT (hoàn tất)

Runtime `DeepSeek-V4-Flash` qua FPT không còn cắt evidence khi tổng text vượt
10.000 ký tự và không còn provider compact 1.024/2.048 token. Toàn bộ query-time
dùng một provider với `max_tokens=8.192`; grounded prompt có guard 400.000 ký tự
để từ chối request bệnh lý trước network mà không âm thầm bỏ nguồn. Final
`topK=5`, document scope, dedup/rerank, coverage, semantic verifier và one-repair
được giữ vì là ràng buộc chất lượng/workflow, không phải giới hạn VRAM.

Test RED/GREEN gồm evidence 21.000 ký tự phủ ba văn bản, prompt lớn hơn giới hạn
cũ 100.000 ký tự và runtime output budget. Verification: full repo 615 test pass
(1 warning phụ thuộc Starlette/httpx), Ruff pass, mypy 96 source files pass.
Không gọi live API trong lát này; tiến trình API đang chạy phải được khởi động
lại để nạp code/config mới. Xem [ADR-0032](../decisions/0032-go-bo-ngan-sach-local-cho-query-time-fpt.md).

## T65 — FPT API cho query-time và ba baseline (đang hoàn tất)

Adaptive workflow đã chuyển từ llama.cpp về `FptWorkflowSettings`/
`FptOpenAIChatClient` với `DeepSeek-V4-Flash`, `temperature=0`; CLI smoke dùng cờ
`--confirm-live-api` và smoke live đã qua. Prompt tiếng Việt, retrieval,
Tree v1.1, Graph/mapping v4.2, Graph extraction và judge độc lập không đổi.
Ba baseline trong `D:\base_line_KLTN` dùng chung cấu hình FPT answer LLM;
`ANSWER_LLM_PROVIDER=llama_cpp` bị từ chối và launcher hiện hành là
`run_rag.ps1` ở gốc repo baseline. Test Standard 31/31, Hybrid 21/21,
Graph 67/67 qua (Graph cần `--basetemp` riêng do thư mục pytest cũ bị khóa).
Full repo chính 614/614 test qua; Ruff qua; mypy trên bốn module migration qua.
Mypy toàn package còn một lỗi annotation ở `workflow/engine.py` thuộc thay đổi
có sẵn ngoài migration. Live API workflow trả HTTP 200/type `ANSWER` cho câu
hỏi về học cải thiện theo quy chế 2022. Live baseline Standard cũng trả câu trả
lời có citation khi dùng cấu hình FPT hiện hành từ repo chính; file `.env` riêng
của baseline hiện trả `AuthenticationError`, cần người vận hành cập nhật key ở
đó trước khi chạy trực tiếp `run_rag.ps1`.

Chưa xóa được sáu thư mục Qwen/llama.cpp đã kiểm kê (~30,9 GiB): lệnh xóa
PowerShell bị môi trường thực thi chặn trước khi chạy, không có dữ liệu nào bị
xóa. Không dùng đường vòng. T65 chưa đánh dấu hoàn tất cho tới khi dọn cache
và xác minh sau xóa.

## T64 — Qwen3 Legal 4B Q4_K_M local qua llama.cpp (2026-09-21)

Toàn bộ query-time LLM (Clarification, Routing, General, Grounded generation,
Semantic verifier và Repair feedback) đã chuyển thành công từ FPT sang backend
local tương thích OpenAI của `llama.cpp`. Mô hình sử dụng là
`luanngo/Qwen3-4B-VietNamese-Legal-Chat` (revision `a3f03d36ff...`), lượng tử
`Q4_K_M` (dung lượng 2,38 GB, SHA-256 `b9212e27...`).

- **Phần cứng & VRAM:** Server chạy trên NVIDIA RTX 2050 4 GB, context 16.384,
  Flash Attention, KV cache Q8 (`q8_0`). Đo đạc thực tế qua `nvidia-smi` chỉ tiêu
  thụ ~2,37 GB / 4 GB VRAM (còn trống ~1,6 GB), không bị OOM hay tràn sang CPU.
- **Tiếng Việt 100%:** Toàn bộ prompt query-time được Việt hóa thống nhất; giữ
  nguyên các trường JSON contract kỹ thuật. Có regression test khóa việc không sót
  chỉ dẫn tiếng Anh.
- **Xác minh trực tiếp:** Live qua FastAPI:
  - Đơn văn bản ("Theo Quyết định 3626/2022, điểm nào được học cải thiện?"): định
    tuyến `STANDARD_RAG`, trả kết quả trong 14,41s, dẫn đúng `Điều 21, Khoản 5`,
    verifier `PASS`.
  - Đa văn bản ("Điểm nào được học cải thiện?"): định tuyến `HIERARCHICAL_RAG`
    (`MULTI_PROVISION`), trả kết quả trong 33,46s, trích dẫn chuẩn cả 3 quy chế
    2010/2014/2022, verifier `PASS`.
- **Chất lượng kiểm thử:** Full test suite 627 passed (1 deprecation warning
  Starlette/httpx), Ruff 0 lỗi, mypy 126 source files passed. Graph extraction
  v4.2/v5 và LLM judge vẫn giữ cấu hình độc lập không bị ảnh hưởng.
  Xem [ADR-0030](../decisions/0030-chuyen-query-time-sang-qwen3-legal-4b-llama-cpp.md)
  và runbook [llama-cpp-qwen3-4b-local.md](../operations/llama-cpp-qwen3-4b-local.md).

## T63 — dọn báo cáo lịch sử (2026-09-17)

`data/reports/` hiện giữ 17 report ở gốc thuộc v4.2/v5, route dev hiện hành
và gold QC; nhánh `bookrag-v5/` vẫn giữ precision report v5. 38 report cũ
(35 ở gốc, 3 trong `_archive/` cũ) được chuyển nguyên byte sang
`output/archives/legacy-reports/`, có ZIP dự phòng. Đã đối chiếu SHA-256
38/38; R2 lock v1/v2 vẫn khớp hash mà không sửa lock/report. Các đường dẫn
report cũ ở những mục trạng thái lịch sử bên dưới là vị trí **khi chạy**, không
còn là vị trí hiện tại. Xem [ADR-0029](../decisions/0029-luu-tru-bao-cao-thi-nghiem-lich-su.md)
và [bản đồ dữ liệu](../../data/README.md).
Full pytest 587 passed (1 deprecation warning Starlette/httpx); Ruff bốn
package và mypy 122 source passed. CLI so sánh pilot lịch sử chạy offline
`PASS`; quality report v4.2/v5 còn `PASS`.

## T62 — dọn artifact Tree–Graph lịch sử (2026-09-17)

`data/processed/` hiện chỉ có 10 artifact Tree v1.1, Graph/mapping v4.2 và bộ
v5; v4.2 vẫn là mặc định, v5 vẫn là nhánh thử nghiệm. 22 Tree/Graph/mapping/
manifest cũ được giữ nguyên byte trong `output/archives/legacy-processed/`
và ZIP dự phòng cùng thư mục cha; 22/22 SHA-256 khớp. Archive bị Git bỏ qua,
người tái lập thí nghiệm cũ cần giữ bản sao địa phương. Config/R2 lock lịch sử
không bị sửa hash; retrieval loader dùng fallback hẹp cho tên cũ vắng mặt.
Các đường dẫn `data/processed/...` cũ ở các phần trạng thái lịch sử bên dưới
là dấu vết **tại thời điểm chạy**, không còn là vị trí file hiện tại. Xem
[ADR-0028](../decisions/0028-luu-tru-artifact-tree-graph-lich-su.md) và
[bản đồ dữ liệu](../../data/README.md).

Full pytest: 583 passed, 1 deprecation warning (Starlette/httpx); Ruff bốn
package và mypy 122 source passed. Quality audit v4.1/v4.2/v5 PASS; loader
hierarchy v1/v4.1/v4.2/v5 nạp offline. T62 chưa đổi corpus, gold QA, kết quả
benchmark hoặc bộ runtime mặc định.

## Bản thảo Chương 2 và cấu hình so sánh (2026-09-15)

Người thực hiện chốt B1/B2/B3/Ours cho bảng A theo ADR-0025. Chương 2 trong
`output/pdf/overleaf-thesis-revised.tex` đã viết cơ sở LLM, RAG/dense/lexical,
Tree–Graph, adaptive routing, grounding/verifier và QLoRA; PDF đã biên dịch để
kiểm tra bố cục. Đây là **thay đổi contract và bản thảo**: B2/B3 chưa có
implementation/config freeze, gold QA/benchmark gate vẫn mở và chưa có kết quả
final run. Thí nghiệm B QLoRA giữ nguyên phạm vi offline theo ADR-0020.

## Giai đoạn 4 và 6 — workflow/API/web đã qua smoke live (cập nhật 2026-09-17)

T34G ngày 17/09 rà nguy cơ overfit T34F: không có nhánh gán sẵn Điều 46–47
hay kết luận Giỏi, nhưng prompt cũ chứa đúng `120 * 5 / 100` và facets chỉ
hoạt động với 2–4 dấu hỏi trong một document. Đã đổi sang hướng dẫn phần trăm
dạng biến, giữ yêu cầu số có căn cứ; sửa câu prompt bị ghép sai. Truy xuất
nhiều vế nay hỗ trợ chấm phẩy/danh sách đánh số có từ hỏi, đồng thời giữ
full query, budget top-5 và document coverage khi so sánh nhiều quy chế.
Test fake retriever phủ ca 2014, so sánh 2010/2022, câu một ý có dấu chấm
phẩy dữ kiện, giới hạn hơn bốn vế và nhiều ngưỡng phần trăm khác 120/5.
Full pytest 575 passed (1 Starlette deprecation warning), Ruff rag_engine/
query_api và mypy 95 source đạt. Smoke FPT ngoài ca gốc hỏi rút học phần
khóa QH-2014 trả `ANSWER`/`PASS`, chỉ dẫn 5115/2014; nội dung chưa được rà
độc lập từng citation theo PDF nên không coi là điểm benchmark.
Heuristic không bảo đảm tìm hết mọi căn cứ; semantic verifier vẫn dùng LLM,
không phải phê duyệt pháp lý độc lập. Không dùng gold để tune runtime.

T34F ngày 17/09 xử lý ca nhiều vế tốt nghiệp của khóa `QH-2022`: trước sửa,
scope bị mở sang ba quy chế vì không nhận dấu gạch nối; retrieval top-5 của
nguyên câu bỏ Điều 47, rồi validator có thể từ chối phép đổi ngưỡng 5% vì
hằng số 100. Sau sửa, scope chỉ 3626/2022, truy xuất riêng từng vế hỏi và
hợp nhất trong top-5; cho phép đổi `100` khi phần trăm có trong chính nguồn dẫn.
Đối chiếu trực quan PDF scan canonical trang 48–50: Điều 46(1)(đ) yêu cầu
ngoại ngữ, Điều 47(10) cho hoàn thành trong 3 năm, Điều 47(5)(a)/(7) đặt hạng
Xuất sắc 3,60–4,00 và hạ một hạng nếu tín chỉ phải học lại vượt 5%.
Lượt live trung gian đã trả lời đúng ý nhưng dẫn nhầm Điều 46(1)(d) cho ngoại
ngữ; semantic verifier cũ vẫn PASS. Vì vậy generator nay nhận đoạn trích ứng
với từng node và verifier kiểm chính đoạn được dẫn. Live API cuối trên nguyên
văn câu hỏi trả `ANSWER`/`PASS` không repair, có citation đúng Điều 46(1)(đ),
Điều 47(10), (5)(a), (7), phép tính ngưỡng `120 * 5 / 100 = 6` tín chỉ và hạng
Giỏi có điều kiện. Full pytest 567 passed (1 Starlette deprecation warning),
Ruff rag_engine/query_api và mypy 95 source đạt. Đây là một smoke, chưa phải
kết quả benchmark/gold; không sửa `data/benchmarks` hoặc đổi Graph mặc định.

T34E ngày 17/09 sửa regression `INTERNAL_ERROR` trên câu GPA `3,68/4,00`:
bộ kiểm từng gọi `int("3,68")` khi loại mốc năm, gây `ValueError`. Nay chỉ
token bốn chữ số nguyên ASCII trong khoảng 2000–2100 mới được xét là năm;
hai dạng dấu phẩy/dấu chấm có test RED/GREEN. Full suite 561 passed, Ruff
`packages` và mypy 95 source passed. Smoke
runtime mới bằng đúng câu hỏi người thực hiện: `ANSWER` sau 161,03 s, lượt
đầu `CALCULATION_MISSING`, lượt sau không issue. Đây là xác nhận không còn
exception ở ca đó, không phải đánh giá độ đúng pháp lý hay latency SLA. Cần
khởi động lại API cũ để nạp mã mới.

T34C–T34D đã hoàn tất kỹ thuật: renderer plain text cho grounded `ANSWER` sau
verifier, gắn
`[E#]` cạnh từng claim và chỉ có mục tính toán khi cần. Trước semantic verifier,
validator số học xác định kiểm biểu thức tín chỉ/GPA, số đầu vào, kết quả, làm
tròn có căn cứ và con số trong kết luận; sai thì đi qua tối đa một repair hiện
có, không tự sửa câu trả lời. Đây không phải bộ kiểm pháp lý độc lập: loại tín
chỉ, công thức và phạm vi quy chế vẫn cần semantic check và human review. Không
đổi API schema, route, model, Graph mặc định hay gold benchmark. ADR-0027 ghi
quyết định. Full suite 558 passed, Ruff `packages` và mypy 95 source đạt.
Live FPT có `ANSWER` cho câu cải thiện điểm (19,61 s, 3 citation) và phép trừ
tín chỉ `128 - 92 = 36` (47,98 s, 1 citation). Đã đối chiếu trực quan Khoản 5
Điều 21 với trang PDF canonical 20 của 3626/2022. Thời gian này chỉ là hai
smoke, không bảo đảm tốc độ/độ đúng trên tập rộng; phần toán học không thay thế
kiểm nghĩa pháp lý.

T34B đã giảm latency ở câu tra cứu quy chế rõ ràng: Clarification/Router dùng
policy xác định trước khi gọi FPT; câu nhiều văn bản đã rõ chọn Hierarchical.
Evidence của câu “điểm nào được học cải thiện?” từ 5 Điều (~20,5 nghìn ký tự)
được thu hẹp có điều kiện xuống 3 Khoản (~1,15 nghìn ký tự), vẫn giữ citation
cho cả ba quy chế. Workflow dùng endpoint chat FPT được công bố, Graph extraction
không đổi endpoint/model. Live smoke sau sửa: load runtime 2,44 s; Clarification
0,00 s; Routing 0,00 s; retrieval 0,24 s; generation 107,92 s; semantic verifier
25,67 s; tổng answer 133,83 s, `ANSWER`, verification `PASS`, 3 citations/3
document. Trước sửa, một run cùng câu tổng 285,49 s rồi lỗi HTTP 524 (các
state 105,40/54,77/0,20/125,13 s). Hai run không phải A/B cố định: latency
FPT biến thiên; thay đổi loại bỏ hai lượt gọi và giảm prompt, không bảo đảm
thời gian phản hồi của provider. Sau đó T34B bổ sung ngân sách 2.048 token chỉ
cho evidence đã thu hẹp (tối đa 3 Khoản/2.000 ký tự); trường hợp khác và retry
do output bị cắt cụt vẫn dùng 8.192. Live smoke mới trên đúng runtime: generation
8,71 s, verifier 12,95 s, tổng 21,87 s, `ANSWER`/`PASS`/3 citation. Một probe
trước đó dùng 2.048 token cũng đạt `ANSWER`/`PASS` trong 19,63 s. Các lần đo
khác nhau và không chứng minh SLA từ FPT. Full suite trước ngân sách compact
536 pytest. Sau ngân sách compact, thêm một live run 24,12 s cũng `ANSWER`/
`PASS`/3 citation; đáp án được đối chiếu tại chỗ với Khoản 5 của các Điều
28/2010, 20/2014, 21/2022 và thang điểm 2010. Full suite cuối 539 pytest,
Ruff rag_engine/query_api và mypy 93 source đều đạt.

T34A đã sửa excessive clarification và phạm vi retrieval. Question analysis tách
năm học lịch sử khỏi năm tuyển sinh: câu “tôi học năm 2011…” lấy nguồn 2010 mà
không hỏi chương trình/trường; câu tra cứu quy chế không có mốc lấy cả ba văn bản
và bắt buộc citation phủ 2010/2014/2022, nếu thiếu thì repair tối đa một lần rồi
abstain. Route công khai vẫn chỉ có ba nhánh. Low-confidence in-scope dùng
`retrievalStrategy=BOTH`, hợp nhất Standard/Hierarchical trong cùng `topK` rồi
chạy một generator/verifier. Runtime vẫn dùng Graph v4.2.

Smoke FPT ngày 16/09: câu 2011 trả `ANSWER`, chỉ dẫn 2010, không Clarification;
router confidence thấp nên dùng `HIERARCHICAL_RAG` + `BOTH`. Câu không mốc trả
`ANSWER`, `HIERARCHICAL_RAG` + `BOTH`, 5 evidence và 3 citation phủ đủ ba văn bản.
Không in hoặc lưu credential/nội dung đáp án trong biên bản smoke.

`AsyncJsonChatProvider`/fake provider, FPT workflow settings tách khỏi Graph,
typed state/response union, Clarification, Routing, General, grounded claims,
deterministic citation checks, semantic verifier và bounded one-repair engine đã
có code/test. Runtime nối Standard v1.1 + Hierarchical Graph v4.2; chưa chuyển
sang Graph v5 mặc dù v5 đã publish kỹ thuật. DeepSeek-V4-Flash qua FPT là model
query-time tạm thời theo ADR-0024; QLoRA 2B/4B chưa triển khai. Không dùng
benchmark v1 cho phát triển workflow. Sau khi người thực hiện cho phép gọi FPT,
provider smoke đã đạt. Route development report ngày 14/09 từng đạt 18/18 nhãn kỳ vọng
(Standard 12/12, Hierarchical 4/4, General 2/2; bỏ qua 4 case không có nhãn),
dataset SHA-256 `e07be417f5450d00c35ac1a3fcdf0ee5c6ab8bdfe3e9b740ff364072004ea819`,
report SHA-256 `e5e7cf09453eb186e826cdc25aede757eb6a3505e733de9577758063bf5971f3`.
Đã sửa parse `normalizedContext: null` và policy câu hỏi một điều/khoản sau
hai run lưu audit (5/18, 14/18); kết quả 18/18 là **development sau tuning**,
không phải held-out/gold hoặc ước lượng generalization. ADR-0026 đã đổi policy
cho câu không mốc, vì vậy report này hiện chỉ là artifact lịch sử và phải đợi
T58A rà lại nhãn trước khi chạy/báo cáo lại. Clarification trace
giữ `normalizedContext` và explicit user context thắng giá trị model mâu thuẫn;
giá trị nhận diện vẫn là dự đoán LLM, đợi T58A/T50B chấm độc lập.

`packages/query_api/` cung cấp health, answers, allowlisted source và SSE có
error envelope ổn định. `apps/api/` chỉ wiring ASGI; `apps/web/` là Next.js demo
typed, có chat states/citation/source/trace. SSE `delta` là đáp án đầy đủ sau
verifier, chưa phải token streaming. Browser E2E có chín kịch bản UI với API
fixture và một kịch bản full-stack Next → FastAPI → AdaptiveWorkflow với
`FakeJsonChatProvider`; test thứ 11 kiểm race khi chọn hai citation, test thứ 12
kiểm mobile. Đã xem screenshot trang Standard/source và mobile. Source API
không lộ đường dẫn file; demo local bind loopback, chưa có auth/rate limit cho
public Internet. Smoke thật qua Query API local TestClient đạt health 200 READY,
answer 200 `ANSWER`/`STANDARD_RAG` (2 citation sau thay đổi T33), trace giữ đúng
document ID và verifier PASS/PASS. Một câu hỏi 2014 khác trả 503
`PROVIDER_OUTPUT_ERROR` ở Grounded khi model không trả cấu trúc hợp lệ; fail
closed, không sinh đáp án thiếu citation. Không coi PASS của cùng LLM là xác
nhận nội dung pháp lý độc lập. Contract:
`docs/specs/adaptive-workflow-api-v1.md`.

Verification cuối 16/09: full pytest 529 passed, Ruff toàn package/app và mypy 119
source files đạt; frontend unit 4 passed, lint/typecheck/build đạt, Chromium
E2E 12 passed, `npm audit` 0 vulnerability. Còn một StarletteDeprecationWarning
từ FastAPI TestClient/httpx;
không ẩn warning hoặc đổi dependency vội. Live load phát cảnh báo FastEmbed
0.8.0 dùng mean pooling cho model dense hiện tại, trong khi manifest index chỉ
khóa model/dim, không khóa pooling/version; chưa kết luận chất lượng retrieval
từ một smoke và không tự rebuild index đang dùng.

## Graph v5 — đã xuất artifact sạch, chưa được chọn làm R2 mặc định

ADR-0023 và T61A–T61E: embedding
`bqbbao6/vietnamese-legal-embedding` revision
`8c751e8ca9395c98ad06d5afaed6281b73e29f9f` cho các lần chạy mới theo ADR-0038;
Graph v5 đã publish trước migration vẫn giữ provenance model cũ. Reranker
`AITeamVN/Vietnamese_Reranker`, LLM `DeepSeek-V4-Flash` qua FPT.
Chốt ngưỡng nhân `current >= previous * 0.6` theo code tác giả, sửa lỗi so sánh
độ dài để chọn hết→NEW, đã đánh dấu trong `gradient_selection.py` và test.
T61A có validator/raw contract và audit thật: REEXTRACTION_REQUIRED cho 1.513
node Tree v1.1. Entity v4 thiếu description và dùng canonical cũ; relation có
2.729 occurrence gắn endpoint canonical. Đã thêm state/alias/identity scope,
unit-level vector visibility, model/LLM adapter, immutable API journal và CLI
extraction có opt-in. Người thực hiện cho phép gọi FPT không hạn mức ngân sách;
runtime vẫn có giới hạn retry/call và không hiển thị credentials.
Extraction độc lập hoàn tất 1.513/1.513 Tree node: 4.128 raw entity mention,
3.513 raw relation. ER run `a905a8c1afba79f1` tạo candidate gồm 3.109 entity,
3.513 relation; candidate vẫn `UNREVIEWED` trước second-pass review. Review FPT
hoàn tất 508/508 batch, 0 failure; proxy override hash-bound duyệt lại 21
`PROVISION` có node Tree một-một và bác 56 quan hệ có `LEGAL_CONCEPT` endpoint
bị bác. `reviewed-candidate.manifest.json` ghi 3.001 entity/2.780 relation đã
duyệt, 108 entity/733 relation bị loại, còn 772 ownership gap. Đây là review
`codex-human-review-proxy`, không phải duyệt độc lập của người thực hiện.

REGULATES precision sample phân tầng 60 case của candidate ban đầu được proxy
chấm 58 đúng/2 sai (96,67%, ngưỡng 95%); hai false positive đã bị loại khỏi
bản xuất. Tỷ lệ này **không** đo riêng các cạnh isolate repair mới. Ownership
đã review 772/772 và đóng 1.475/1.475 provision đúng một
`MAPPED_TO`. Isolate audit 626 case được rà toàn bộ; vòng phản biện quan hệ
độc lập rà 439/439 proposal hợp cấu trúc, bác phần lớn và proxy bác thêm 42
cạnh yếu theo evidence. Final isolate giữ 101 `MISSED_RELATION` được duyệt,
513 `JUSTIFIED_RETRIEVAL_ONLY`, 12 `INVALID_OR_DUPLICATE`; không còn
`MISSING_ENTITY_ENDPOINT` chưa phân loại. Review là
`codex-human-review-proxy`, **không phải phê duyệt độc lập của người biên soạn**.

`data/processed/clean-graph-v5.json`, mapping, redirect, canonical, unresolved
và `graph-build-v5.manifest.json` đã được xuất đồng bộ, `PUBLISHED_CLEAN`:
3.001 entity, 3.651 relation, 1.475 ownership, 101 isolate repair, 2 precision
correction. `data/reports/processed-artifact-quality-v5.json` đạt `PASS` trên
1.513 Tree node; còn 169 full isolate và 497 semantic isolate (trong đó 328
structural-only), được giữ để truy hồi trực tiếp chứ không tự tạo cạnh ngữ nghĩa.
Publication lặp lại cùng input cho cùng hash; 355 test `rag_engine`/
`eval_harness`, Ruff và mypy 85 source file đạt.

Paired development dùng config matched, cùng Standard/index/Tree và 16 grounded
case: Recall@5 của Standard 0,7708; Hierarchical v5 0,7500, so với v4.2 matched
1,0000. Có 5 case giảm recall; hai run v5 có cùng signature
`a2d3effcc8d1c36e288d7d740f0fda0653768e0459cf95d353f8137abd55bdc4`.
So sánh tại `data/reports/hierarchical-rag-pilot-v4-2-v5-matched-comparison.json`
trả `REVIEW_REQUIRED`. Đây là kiểm retrieval trên development, không phải
answer-quality benchmark; giữ v4.2 làm baseline, chưa chuyển R2 mặc định sang v5.

## Matched reranker — đã kiểm development, chưa phê duyệt R2

ADR-0022: giữ Standard v1.1 nguyên trạng, thêm config
`configs/retrieval/hierarchical-v4-2-matched.yaml` với token-overlap rerank tắt hẳn.
Config/control cũ giữ nguyên; không sửa Tree/Graph/index hoặc câu/nhãn development.
Trên 16 grounded dev: Recall@5 Standard/Hierarchical 0.770833/1.000000;
relevance MRR@5 0.488542/0.651042. Control Hierarchical 0.640625;
không có Recall regression và hai matched run có cùng signature
`cda559d3928032d2f5c2cb67d2107da5dc766bbd42f598b17623d6e796c4c039`.
Report: `data/reports/hierarchical-rag-pilot-v4-2-matched-comparison.json`.
Verification: 316 tests/Ruff/mypy đạt; lệnh và giới hạn ở ADR-0022.
Đây là development retrieval, không phải answer accuracy/gold evaluation.
T59 chỉ xong lát reranker; T57/T58/T58A và protocol còn mở. Chưa tạo hoặc duyệt gold.

## Phạm vi đánh giá đã chốt — scorer development đã có, benchmark cuối chưa chạy

Theo yêu cầu người thực hiện và ADR-0021, chỉ đánh giá nghiên cứu Tầng 2 (semantic/
retrieval) và Tầng 3 (answer/verifier). Specification v0.18.1, framework mục 4/5
và plan/todo đã đồng bộ contract/denominator/task. Tầng 1 và Tầng 4 trong framework
chỉ giữ tham khảo; gate nguồn/hash và integration/browser E2E vẫn bắt buộc.

Ngày 18/09 đã có scorer thuần T50A cho group Recall@5/MRR@5/Context Precision@5
trên final context và judge T50C độc lập trên fixture/development trong
`packages/eval_harness/`. Judge FPT được ghim `DeepSeek-V4-Flash`, `temperature=0`;
unit test dùng fake/HTTP mock, không gọi live. Package đạt 52 test, Ruff, mypy;
full suite 608 passed, một warning Starlette.

T58/T58A/T59 vẫn phải khóa gold/semantic contract/protocol trước final run; T59A
chưa human-calibrate judge. T50B/T50D và T50 runtime/report wiring cũng còn mở;
chưa có điểm answer benchmark cuối hoặc phê duyệt R2/B1. T54 vẫn là component
evaluation của Ours, không tính Behavior/E2E Success.

## Sửa lỗi review — bộ kết quả mới

Theo yêu cầu người thực hiện, F01–F05 bổ sung sửa lỗi ADR-0019. Bộ đang dùng để
kiểm tra sau sửa là:

- Tree: `data/processed/clean-tree-v1-1.json` (1.513 node).
- Graph: `data/processed/clean-graph-v4-2.json` (1.664 entity, 2.574 relation).
- Mapping: `data/processed/entity-tree-mapping-v4-2.json`.
- Manifest: `data/processed/review-correction-v4-2.manifest.json`.
- Config: `configs/retrieval/hierarchical-v4-2.yaml`, `standard-v1-2.yaml`.
- Index mới: `data/indexes/standard-v1-1/`, 164 Điều; không ghi đè index v1.
- Quality: `data/reports/processed-artifact-quality-v4-2.json`, `PASS`.
- Pilot: `data/reports/hierarchical-rag-pilot-v4-2.json`.

Parser bổ sung sourceFragments để ghép theo thứ tự nguồn. Migration xác nhận mọi
ID/nội dung/provenance/review cũ không đổi; `clean-tree.json` gốc giữ nguyên. Resolver
Điều trả cùng text/phạm vi trang như retrieval. Metric đã bỏ prefix matching và
pilot chặn trộn phiên bản config/artifact trước khi mở index.

Ba DEFINED_IN sai bị bác có evidence/lý do trong
`data/graph_extraction/review-correction-v4-2.json`; không tự tạo cạnh thay thế.
Graph có 4 full isolate, 213 semantic isolate. Full isolate mới là khái niệm chương
trình liên kết do đối tác nước ngoài cấp bằng: vẫn giữ entity/evidence/mapping ở
trạng thái RETRIEVAL_ONLY vì nguồn chỉ liệt kê, không định nghĩa. Redirect v4.1
giữ nguyên do không thay danh tính entity.

Development manifest v1.1 chỉ rebind Tree; bộ 22 câu/nhãn không đổi, trong đó 16
câu grounded dùng cho pilot. Recall@5 mới: Standard 0,7708; Hierarchical 1,0000.
Đây không phải held-out benchmark hoặc chất lượng câu trả lời cuối. R2 lock v2
cũ là lịch sử, không xác nhận implementation sửa lỗi hiện tại; chưa có phê duyệt
R2 mới và chưa bắt đầu xây gold benchmark trong đợt sửa này.

Verification: 313 tests passed; Ruff/Mypy đạt. Chưa có full visual PDF audit hoặc
full human semantic Graph audit. Các phần trạng thái v4/v4.1 bên dưới mô tả lịch sử.

## Đã khóa

- Đề tài: hệ thống truy vấn quy chế đào tạo đại học dựa trên RAG thích ứng.
- Corpus: đúng ba logical document 3079/2010, 5115/2014 và 3626/2022.
- Kiến trúc đích: Clarification, Standard RAG, Hierarchical Legal Tree–Graph RAG,
  General LLM, grounded answer và citation/applicability verifier.
- Nhánh nghiên cứu QLoRA: Qwen 2B/4B (ADR-0020); deadline cả sản phẩm và báo cáo
  là 20/11/2026. Lịch điều chỉnh trong `tasks/plan.md` là đề xuất chờ xác nhận.
- Tree theo ADR-0003 chỉ lưu `CONTAINS` và có `DOCUMENT_PART`. Ontology Graph v2
  theo ADR-0013 vẫn giữ bốn entity, bổ sung relation thứ sáu `REGULATES`, tách
  structural/semantic/grounding layer, canonical redirect và `RETRIEVAL_ONLY`.
- Theo ADR-0004, Qwen text LLM được dùng sau deterministic validation để phát hiện
  ca Tree đáng ngờ; LLM không sửa node và không thay human-review gate.
- Theo ADR-0006, audit được phép đổi model khi resume nhưng phải giữ model thật của
  từng node/failure và danh sách model của toàn batch.
- Theo ADR-0005, chỉ evaluation schema và development set 20–30 câu đi trước
  retrieval; benchmark test khoảng 150 câu được biên soạn/khóa sau checkpoint R2.
- Theo ADR-0007, toàn bộ candidate entity và relation phải do LLM sinh; rule chỉ
  validate/normalize output và không được tự tạo candidate.
- Theo ADR-0008, Standard RAG v1 dùng chunk cấp Điều đã aggregate descendants,
  multilingual MiniLM + `Qdrant/bm25` và weighted RRF dense 1/lexical 10.
- Theo ADR-0009, T25–T26 dùng `DeepSeek-V4-Flash` qua endpoint FPT Marketplace đã
  khóa; request non-streaming/bounded và mọi output phải qua grounding validator.
- Theo ADR-0010, relation có hướng/endpoint cố định, T26 dùng một Điều/context với
  catalog tham chiếu trong cùng logical document và ngân sách 16.384 output token.
- Theo ADR-0011, LLM vòng hai chỉ tạo review proposal; final decision/override phải
  được reviewer proxy xác nhận và khóa hash. Chỉ candidate `APPROVED` có evidence và
  endpoint hợp lệ được publish vào clean graph.
- Theo ADR-0016, Graph v4 final phải đóng ownership cho mọi `PROVISION`; isolate
  hợp lệ được giữ `JUSTIFIED_RETRIEVAL_ONLY`, còn document-coverage policy chỉ
  kích hoạt cho câu hỏi nêu rõ ít nhất hai năm thuộc corpus.

## Đã triển khai

- Package `packages/data_pipeline` có inventory allowlist, phân loại trang,
  extraction/routing, VLM client/batch có validation và ghép Markdown.
- CLI `uv run edu-law data ...` gọi package thay vì script rời.
- Kết quả hiện có tại `data/interim_markdown/` được giữ nguyên và không track Git.
- Report hiện tại đánh dấu đủ ba document/158 trang là `complete`, không còn
  `PENDING_VLM`, `FAILED` hay trang cần review.
- T05 đã có clean-data schema Pydantic cho stable node identity, hierarchy,
  source/normalized text và provenance canonical; golden fixture bao phủ
  `PDF_TEXT`, `QWEN_VL`, `SUPPORT_TEXT` cùng mapping scan/text 3626.
- T05A đã có contract/context, Qwen JSON-mode adapter và evidence validator cho
  suspicious finding. Unit test dùng HTTP mock; live audit ghi provenance thật cho
  `qwen3.7-max`, `qwen3.7-plus`, `qwen3.6-plus`, `qwen3.6-max-preview` và
  `qwen3.5-plus`.
- T06–T09 đã được đối chiếu trên artifact thật: inventory có đúng ba canonical và
  một support representation; 158/158 trang có route/reason, gồm 55 `PDF_TEXT`,
  52 `SUPPORT_TEXT` và 51 `QWEN_VL`; ba document đều `complete`.
- T10–T11 đã có normalization idempotent, parser cấu trúc pháp lý, stable ID và
  deterministic Tree validator. Candidate có 1.513 node thuộc đúng ba document;
  report validation đạt và stable rerun cho cùng SHA-256. Parser loại footer hành
  chính và hỗ trợ annotation `TREE_SCOPE` đã review cho đoạn không đánh số. 19
  annotation được khóa bằng SHA-256 allowlist trong front matter; parser từ chối
  annotation không được duyệt để output PDF/VLM không thể điều khiển cấu trúc Tree.
- T12 đã có workflow/CLI cho manifest audit, batch Qwen có thể chạy tiếp, human
  review gắn hash và publisher xác định. Manifest offline trên dữ liệu thật bao phủ
  1.513/1.513 node và chọn 80 node bắt buộc review. Prompt v6 dùng non-thinking,
  `subjectNodeId`, một repair retry và target order SHA-256 để lấy mẫu trải đều.
- Lượt review đã sửa ba nhóm lỗi có bằng chứng canonical: footer/chữ ký lọt
  vào node pháp lý; điểm `d)` thứ hai của 5115/2014 thực tế là `đ)`; và đoạn
  nối trang Điều 35 bị VLM lặp/suy diễn. 19 annotation phạm vi được thêm để
  citation không gắn quy định chung vào điểm cuối.
- Audit cuối bao phủ 1.513/1.513 target: tái dùng 1.371 report Qwen chỉ cho
  context không đổi; 136 context bị vô hiệu hóa sau hiệu đính và 6 output model
  không hợp lệ được chuyển thành failure bắt buộc review. Không tạo kết quả
  LLM giả khi API trả HTTP 403 do hết quota.
- `human-review.json` ghi minh bạch reviewer được người dùng ủy quyền, đã xử lý
  311 node review và 132 finding review. Clean Tree đã publish tại
  `data/processed/clean-tree.json`; quality report `PASSED` tại
  `data/reports/clean-tree-quality.json` với đúng ba document/1.513 node.
- Quality gate toàn repo: 320 test, Ruff và mypy toàn bộ ba package đều đạt ngày
  2026-08-30. Pytest
  phải dùng basetemp dưới `repo/tmp` để các test allowlist artifact T25–T26 chạy
  đúng ranh giới an toàn.
- T19 đã có package `rag_engine` và contract bất biến `RetrievalRequest`,
  `Evidence`, retrieval trace, `Retriever`; fake Standard/Hierarchical dùng chung
  interface và không làm lộ backend index.
- T13–T14 đã có package `eval_harness`, schema/leakage validator và development
  set 22 câu tại `data/benchmarks/development-v1.jsonl`; manifest khóa hash dữ
  liệu và Clean Tree, không phải benchmark test 150 câu.
- T20 pilot đã so sánh 10 biến thể trên 16 grounded development case. Cấu hình
  được chọn đạt Recall@5 0,7708; token-overlap reranker không cải thiện nên không
  được đưa vào baseline.
- T21–T23 đã có Qdrant local index builder/CLI idempotent, Standard Retriever
  dense+lexical weighted RRF và Source Resolver khóa canonical path. Index thật có
  164 Điều thuộc đúng ba document; direct report đạt Recall@5 0,7708, MRR 0,4885,
  median latency 93,98 ms và lấy được evidence đúng cho 13/16 grounded case.
- T24 đã có graph schema/JSON serializer nạp được NetworkX `MultiDiGraph`. Contract
  giới hạn đúng bốn entity/năm relation, yêu cầu evidence/model/prompt/review và
  chỉ cho phép extraction method `LLM`; fixture chỉ dùng kiểm thử, chưa phải graph
  trích xuất từ corpus.
- T25 đã có provider adapter FPT/DeepSeek, typed settings/errors, prompt JSON-only,
  entity grounding validator và full runner có checkpoint/retry. Live extraction v3
  ngày 2026-08-24 hoàn tất 167/167 context, 0 failure. Artifact hợp nhất có 1.033
  occurrence và 860 candidate duy nhất; 1.034/1.034 evidence đều tồn tại và nguyên
  văn trong clean Tree, đủ cả 167 source context, hash report khớp và mọi candidate
  vẫn là `LLM`/`UNREVIEWED`.
- Review mẫu có chủ đích bao phủ toàn bộ 3 `DOCUMENT` và 8 `COHORT_PERIOD`: ba
  document hợp lệ; bốn cohort theo QH2010/QH2014/khóa tuyển sinh 2022/2024 hợp lệ;
  bốn false positive là khái niệm “khóa học/khóa tuyển sinh” chung và sinh viên năm
  thứ hai/thứ ba. Kết quả này xác nhận review gate là bắt buộc; artifact extraction
  không bị sửa hoặc tự động phê duyệt.
- T26 đã có prompt/policy năm relation, batch/smoke/full runner có checkpoint/retry,
  mã lỗi chẩn đoán an toàn và bước hợp nhất offline. Live extraction v5 hoàn tất
  167/167 context, 0 failure; 923 occurrence hợp nhất thành 911 candidate duy nhất,
  gồm 622 `MAPPED_TO`, 215 `DEFINED_IN`, 62 `REFERS_TO`, 10 `APPLIES_TO` và 2
  `SUPERSEDES`. Toàn bộ candidate giữ `LLM`/`UNREVIEWED`.
- Review T26 phân tầng 39 relation (ba mẫu/mỗi document cho `MAPPED_TO`,
  `DEFINED_IN`, `REFERS_TO` và toàn bộ `APPLIES_TO`/`SUPERSEDES`) chấp nhận 35,
  loại 4 false positive. Kết quả lưu tại
  `data/graph_extraction/relation-review-sample-v5.json`; review gate đầy đủ vẫn bắt
  buộc trước graph retrieval.
- T27 đã có review runner batch/checkpoint/retry, exact-coverage gate, override set
  hash-bound, entity–tree mapper và clean graph builder xác định. Proposal v3 hoàn
  tất 104/104 batch, 0 failure và phủ đủ 1.771 candidate. Review cuối có 66 hiệu
  chỉnh minh bạch của `codex-human-review-proxy`, chấp nhận 854/860 entity và
  869/911 relation; 6 entity cùng 42 relation bị giữ trong unresolved report.
- `data/processed/clean-graph.json` có 854 node/869 edge, đúng ba `DOCUMENT`, mọi
  item đều `APPROVED`, không có dangling endpoint và nạp được bằng NetworkX.
  `entity-tree-mapping.json`, unresolved report và build manifest đã được xuất;
  rebuild giữ nguyên byte/hash. Candidate artifact và clean Tree vẫn giữ trạng thái
  nguồn riêng, nên `reviewStatus: UNREVIEWED` trong `clean-tree.json` không phải lỗi
  của graph review.
- T28 đã có `GraphTraverser`, typed config/result/trace và repository-safe loader.
  Traversal BFS xác định chỉ dùng entity/relation `APPROVED` trong allowlist, không
  lặp cycle, mặc định 1 hop và hard-cap 2 hop/20 node tính cả seed. Trace giữ cạnh,
  hướng, hop và supporting tree node; fan-out bị cắt báo `NODE_LIMIT`. Fixture đối
  kháng và smoke trên clean graph thật đều đạt, không gọi LLM API.
- T29 đã có `TreeExpander` và `HierarchicalRetriever`. Bốn tree operator có giới
  hạn; reference chỉ resolve qua `REFERS_TO` đã duyệt. Typed entity resolution giữ
  alias/rule provenance, graph/tree được ánh xạ về article aggregate, hợp nhất với
  Standard bằng weighted RRF + token-overlap rồi sắp context theo cấu trúc. Mọi
  graph/tree trace giữ bound/truncation; child/parent chiếu về article nguồn không
  được tự cộng điểm.
- T30 và Checkpoint R2 đã đạt. Paired pilot trên 16 grounded development case đạt
  Recall@5 Standard/Hierarchical `0,7708/1,0000`, relevance MRR
  `0,4885/0,7417`, cứu 5 ca và không regression. Runner từ chối split benchmark,
  hai lần chạy giữ result signature `290522e6cd3d1af4f81b6698a94ff2332aef4b303d00fce5a11319e1c9983072`.
  Review mẫu proxy được lưu tại `docs/status/r2-pilot-review.md`; cấu hình/hash khóa
  tại `configs/retrieval/r2-lock-v1.json` theo ADR-0012.
- Chẩn đoán hậu R2 có lệnh offline `uv run edu-law-rag visualize-graph`. Clean graph
  đầy đủ có 112 weak component nhưng đúng một giant component 743/854 node
  (`87,0%`) và 111 node cô lập; 106/111 node cô lập là `LEGAL_CONCEPT`. Khi bỏ
  cạnh cấu trúc `MAPPED_TO`, giant component giảm còn 28 node (`3,3%`), cho thấy
  graph hội tụ mạnh về cấu trúc tài liệu nhưng quan hệ ngữ nghĩa liên khái niệm còn
  thưa. Artifact xem tương tác và báo cáo nằm trong `data/reports/` và không thay
  đổi graph/config đã khóa tại R2.
- Checkpoint GQ0 đã được người thực hiện duyệt ngày 27/08/2026. T30A có lệnh offline
  `uv run edu-law-rag audit-graph-quality` và report hash-bound
  `data/reports/processed-artifact-quality-v1.json`. Baseline đạt `PASS`: Tree 1.513
  node/0 isolate; Graph 854 entity/869 relation, 111 full isolate, 565 semantic
  isolate, 454 structural-only; mapping và manifest đều nhất quán; 248 alias phrase
  collision ảnh hưởng 468 entity. Hai lần chạy giữ nguyên SHA-256
  `dd5eaddadfb46cca83f37882cb933a574792cba18c965dee48349364bc0d5f97`.
- T30B đã ghi ADR-0013 và Specification v0.10.0, thêm contract `REGULATES`
  (`PROVISION → LEGAL_CONCEPT`), relation layer, virtual `SUPPORTED_BY` và trạng thái
  tham gia `SEMANTIC_CONNECTED`/`RETRIEVAL_ONLY`. Pipeline extraction v1 vẫn dùng
  allowlist năm relation riêng để artifact lịch sử tiếp tục nạp/tái lập được.
- T30C đã tạo manifest xác định 253 identity case từ Clean Graph v1: đúng 248
  phrase collision, 2 exact-canonical duplicate và 5 near-duplicate. LLM proposal
  `entity-resolution-v6` hoàn tất 64/64 batch, 0 failure sau checkpoint/retry và phủ
  chính xác 253/253 case. Proposal có 18 merge group, 484 alias suppression và một
  nguồn redirect bị đề xuất tới hai canonical ID; artifact này được giữ nguyên làm
  proposal và đã qua reconciliation/final review ở T30D.
- T30D đã khóa final review 253/253 case bằng override có hash/evidence. Hai nhóm
  redirect xung đột được quy về canonical nhất quán; ba merge quá rộng được đổi
  thành keep-separate/suppress-alias; ba document mention bị gán nhầm `PROVISION`
  bị reject. Artifact `canonical-entities-v2.json` có 839 entity, 12 redirect gộp
  evidence và 5 phrase mơ hồ khác loại được khai báo tường minh. Resolver không cắt
  một nhóm mơ hồ chỉ theo `limit`/entity ID. Rebuild giữ nguyên SHA-256 của final
  review/canonical/redirect lần lượt là `16239695…`, `6e6f81cf…`, `f1592eff…`.
- T30E đã hoàn tất live full run v6: smoke đạt 5/5, full report đạt 167/167 context
  và 0 failure sau checkpoint/retry. Retry runner cô lập lỗi request theo context
  nhưng vẫn dừng khi rate-limit. Hợp nhất xác định 1.192 occurrence thành 1.183
  candidate, gồm 621 `MAPPED_TO`, 91 `DEFINED_IN`, 53 `REFERS_TO`, 5 `APPLIES_TO`,
  2 `SUPERSEDES` và 411 `REGULATES`; 0 self-loop, 0 dangling endpoint và 0 evidence
  sai/thiếu.
- T30F và Checkpoint GQ2 đã hoàn tất. Second-pass review đạt 79/79 batch, 0 failure
  sau retry; reviewer proxy khóa 35 override và loại 12 relation. Precision review
  `REGULATES` phân tầng đạt 60/60 = 100% (gate 95%). Clean Graph v2 có 839 entity,
  1.171 relation, trong đó 400 `REGULATES`; 514 entity `SEMANTIC_CONNECTED`, 325
  `RETRIEVAL_ONLY`, 12 `MERGED`, 3 `REJECTED`. Graph/mapping có 0 dangling,
  0 self-loop, coverage 100%; audit PASS và rebuild deterministic. Clean Tree vẫn
  1.513 node, ba component, 0 isolate và giữ SHA-256 `81f58a9d…`.
- Coverage repair theo ADR-0014 đã hoàn tất: full run đạt 30/30 context, 0 failure,
  gồm 10 `PROPOSED_RELATION`, 18 `NO_VALID_RELATION`, 2 `ENTITY_REVIEW`. LLM
  second-pass duyệt 8/11 relation và bác 3; publisher additive tạo Clean Graph v3
  với 839 entity/1.179 relation và ownership đúng 624/624 `PROVISION`. Audit
  Tree/Graph/mapping/manifest v3 đạt `PASS`; full isolate giảm 22→17, component hai
  node không còn, giant component đạt 822/839 (98,0%).
- T30H đã hoàn tất trên Graph v3. HTML self-contained có ba lớp `FULL`, `SEMANTIC`,
  `GROUNDING`, hiển thị participation/redirect/Tree provenance. Semantic view có
  555 cạnh, 320 isolate; Grounding có 2.352 node và 2.534 cạnh ảo nhưng các cạnh
  `PARENT_OF`/`SUPPORTED_BY` không đi vào clean graph, traversal hoặc semantic
  metric. Chrome headless mở trang, tìm đủ ba ví dụ task và không có console lỗi.
- T30J đã hoàn tất contract/batch Entity Extraction v4 theo ADR-0015. Hai pass
  `PROVISION`/`CONCEPT` tạo 406 context và bắt buộc disposition cho đủ 1.475 target
  ở mỗi pass; không còn trần tám entity/Điều. Smoke cân bằng ba văn bản đạt 6/6
  sau retry. Batch 24 target bị loại vì cùng context lặp HTTP 524; batch 16 bị
  loại vì full pilot có 8/43 context lỗi. Cấu hình khóa 12 target/context, 32.768
  output token, concurrency 4. Full run T30K đạt 406/406 và 0 failure sau retry
  cùng split repair chọn lọc 6→3→1 target; không có candidate nào do rule sinh.
  Hợp nhất 1.058 occurrence thành 945 candidate và đủ 2.950 disposition. ID
  `PROVISION` đã được scope bằng evidence node sau khi phát hiện 10 collision do
  cùng tên khác node/văn bản. Semantic review đạt 48/48 batch, 0 failure, phủ
  945/945 (942 approve, 3 reject) và đã được final bằng reviewer proxy. Review
  disposition tiếp theo khóa đủ 20/20 ca còn mở: 11 `COVERED_BY_ENTITY`, 9
  `NO_ENTITY_REQUIRED`, 0 `REEXTRACTION_REQUIRED`. Catalog identity cuối giữ
  823/839 entity v2, retire 16 và hợp nhất thành source 1.694 entity. DeepSeek
  identity review đạt 241/241 case; 235 case được tái sử dụng chỉ khi payload case
  trùng tuyệt đối và 6 case gọi live. Final review dùng 8 override có evidence để
  phá redirect cycle và publish `canonical-entities-v4.json` gồm 1.667 entity cùng
  `entity-redirects-v4.json` gồm 27 redirect. Rebuild lặp lại cho cùng byte/hash và
  `unresolvedDispositionCount = 0`; T30K hoàn tất.
- T30L đã hoàn tất. Relation v4 đạt 405/405 context, 0 failure và hợp nhất 2.406
  candidate; second-pass review duyệt 2.388, bác 18. Precision sample phân tầng
  đạt 60/60 = 100%; build Graph/Mapping v4 lặp lại giữ cùng byte/hash.
- T30M đã hoàn tất selective isolate audit. Trong 399 case, final review phân loại
  178 `MISSED_RELATION` và 221 `JUSTIFIED_RETRIEVAL_ONLY`; không còn isolate chưa
  phân loại hoặc endpoint thiếu. Repair publish thêm 178 semantic relation.
- Quality gate sau repair phát hiện 10 `PROVISION` mới thiếu ownership. Mười context
  được gửi DeepSeek-V4-Flash, review vòng hai duyệt 10/10 `MAPPED_TO`; publisher
  final kiểm lại đúng 1.250/1.250 provision thuộc một document cùng nguồn.
- Graph v4 final tại `data/processed/clean-graph-v4-final.json` có 1.667 entity và
  2.576 relation; mapping final đồng bộ. Quality report `PASS`: Clean Tree 1.513
  node/0 isolate, Graph còn 7 full isolate và 213 semantic isolate, trong đó 206
  structural-only. Bảy full isolate đều là `LEGAL_CONCEPT` đã được final
  `JUSTIFIED_RETRIEVAL_ONLY`, không bị ép nối bằng cạnh yếu.
- Topology v4 có 8 component, giant component 99,58% và kết luận `CONVERGENT`.
  HTML self-contained nằm tại `data/reports/clean-graph-v4-visualization.html`.
- T30G/T30I đã hoàn tất trên Graph v4 final. Hai pilot độc lập giữ result signature
  `66d102df…`; Hierarchical Recall@5 đạt `1,0000`, MRR `0,6406`, cứu 5 case Standard
  bỏ lỡ và không regression top-5. So với R2-v1, Recall@5 không đổi; MRR giảm
  `0,1010` đã được giải thích do catalog giàu hơn đưa thêm evidence hợp lệ lên
  trước required node, không phải mất evidence khỏi top-5.
- `configs/retrieval/r2-lock-v2.json` đã khóa kỹ thuật Tree, development set,
  index, Graph/Mapping final, redirect, audit, report, config và implementation.
  Trạng thái là `READY_FOR_USER_APPROVAL`; chưa được coi là người thực hiện đã duyệt.
- T30N đã hoàn tất theo ADR-0017. Batch hash-bound gửi đúng 2 ca relation repair tới
  DeepSeek-V4-Flash; extraction đạt 2/2, second-pass review duyệt `REGULATES` cho
  “Tín chỉ không đạt” và bác `DEFINED_IN` cho “hình thức đào tạo”. Quyết định bị bác
  không được ép publish.
- Cleanup plan phủ đúng 7/7 full isolate của Graph v4 final: giữ 3 retrieval-only,
  gộp “hình thức chính quy” vào “Đào tạo chính quy”, retire 2 cụm mô tả và thêm 1
  relation đã duyệt. Graph v4.1 tại `data/processed/clean-graph-v4-1.json` có 1.664
  entity/2.577 relation; mapping và redirect v4.1 đồng bộ.
- Quality v4.1 `PASS`: Tree 1.513 node/0 isolate, ownership 1.250/1.250 `PROVISION`,
  3 full isolate và 209 semantic isolate (206 structural-only). Topology `CONVERGENT`,
  giant component 99,82%; HTML tại `data/reports/clean-graph-v4-1-visualization.html`.
- Hai paired pilot v4.1 trước refactor giữ cùng signature `528e1d59…`, Recall@5 `1,0000`, MRR
  `0,6406`, không regression so với v4. R2 lock đã trỏ tới đầy đủ artifact v4.1 và
  đang chờ người thực hiện phê duyệt.
- T56 đã hoàn tất theo ADR-0018. `rag_engine` được tổ chức theo `providers`,
  `retrieval`, `graph` và `cli`; Graph tách tiếp entity/relation/review/publication/
  quality, còn test phản chiếu cùng capability. Entity v1, relation context v1 và
  graph publisher v1–v3 đã bị loại khỏi code; Graph v4/v4.1 là implementation
  canonical. CLI giữ entry point cũ nhưng `main.py` chỉ còn wiring, command
  registration/dispatch nằm trong module capability. Toàn repo đạt 297 test, Ruff
  và mypy. SHA-256 Clean Tree, Graph v4.1, mapping và redirect giữ nguyên.
- Paired pilot được chạy lại hai lần sau refactor và cùng result signature
  `7a200d02…`; Recall@5 `0,7708/1,0000`, MRR `0,4885/0,6406`, 0 regression so với
  v4. `r2-lock-v2.json` đã cập nhật implementation/report/comparison/review hash,
  vẫn giữ `READY_FOR_USER_APPROVAL` và không mở benchmark gate.

## Chưa triển khai

- Adaptive workflow, answer generator và citation verifier.
- Benchmark khoảng 150 câu, QLoRA, API và web demo.

Không tạo placeholder cho các phần này. Specification mô tả thiết kế đích;
`tasks/todo.md` quyết định thứ tự triển khai.

## Bước tiếp theo

T30A–T30N/R2-v2 là checkpoint kỹ thuật lịch sử cho Graph v4.1. Sau F01–F05,
baseline hiện hành là Tree v1.1/Graph v4.2; lock v2 không tự chứng nhận bộ mới.
Cần audit nguồn có giới hạn, khóa lại artifact/config/index/implementation và xin
phê duyệt R2 cho bộ hiện hành trước T15–T18. T57 chỉ là gate kỹ thuật, không tạo
metric/gold riêng cho Tầng 1. Bắt đầu contract T58/T58A rồi chốt protocol T59;
chi tiết ở `tasks/todo.md`, chưa triển khai và chưa tự mở benchmark gate.

Có thể phát triển workflow, chuẩn bị SFT/pilot và viết chương phương pháp trên
development set trong khi chờ benchmark. Benchmark chỉ dùng đánh giá cuối;
không dùng output test để tune retrieval, graph, router, prompt hoặc SFT.

## Cập nhật embedding ngày 25/09/2026

- ADR-0038 thống nhất `bqbbao6/vietnamese-legal-embedding` revision
  `8c751e8ca9395c98ad06d5afaed6281b73e29f9f`, 768 chiều, L2-normalized.
- Query dùng `query: `; corpus và entity representation dùng `passage: `.
- Runtime chính đã chuyển sang `configs/retrieval/standard-v1-2.yaml`; index Qdrant
  mới có 164 Article point và đã qua truy vấn smoke.
- Gradient ER model smoke mới đạt với embedding 768 chiều và reranker cũ. Graph v5
  đã publish trước migration vẫn là artifact lịch sử dùng model ghi trong ADR-0023.
- Standard baseline đã dựng lại 512 vector; Hybrid đã dựng lại BM25 trên đúng 512
  chunk khóa (`eb4da80a…`) và tái sử dụng dense index đó. KG-RAG baseline không dùng
  embedding.
- Paired development 16 case chạy lặp hai lần có cùng result signature
  `7b7a39ee…`: Standard Recall@5 `0,7917`, Hierarchical Recall@5 `1,0000`. Report
  nằm tại `data/reports/hierarchical-rag-pilot-v4-2-embedding-v1-2.json` và bản
  repeat; đây là development, không phải gold benchmark cuối.
- Kết quả retrieval cũ không đại diện cho cấu hình v1.2; cần chạy lại benchmark đã
  khóa trước khi dùng số liệu trong báo cáo cuối.

## Development quality check 40 câu ngày 25/09/2026

- Đã lấy mẫu phân tầng bằng seed `20260925` từ 200 candidate chưa duyệt: 12 direct,
  12 synthesis/comparison, 12 scenario/calculation, 2 clarification và 2
  insufficient-evidence. Manifest giữ SHA-256 nguồn/mẫu và không đổi trạng thái
  `CANDIDATE_UNREVIEWED`.
- Adaptive workflow hiện hành đã chạy đủ 40/40 câu và checkpoint từng case trong
  `tmp/development-quality-check-40-seed-20260925/`. Đây là diagnostic development,
  không phải benchmark cuối và không mở gate T58/T59/T59A.
- Trên 36 câu grounded: Recall@5 `0,5926`, MRR@5 `0,6736`; Context Precision@5
  `INCOMPLETE` vì chưa có relevance label cho context ngoài gold.
- Judge `deepseek-flash`, `temperature=0`, chấm `POST_VERIFIER` hoàn tất 36/36 ca
  eligible: Citation/Reasoning/Conclusion Accuracy `0,6667/0,7778/0,7778`, Strict
  3/3 Pass `0,6667`. Bảy grounded case không có answer được chấm 0; không còn
  `EVALUATION_FAILED`.
- Policy judge là `FINAL_TOP5_PLUS_ALL_CITED_EVIDENCE`: final top-5 cộng toàn bộ
  evidence được answer trích dẫn. Policy được áp dụng lại cho toàn bộ 29 answer để
  tránh trộn cách chấm sau khi full context vượt giới hạn 100.000 ký tự.
- Breakdown Recall@5: direct `0,7500`, synthesis/comparison `0,2778`,
  scenario/calculation `0,7500`. Hai clarification đều trả answer thay vì hỏi thêm;
  insufficient-evidence đúng 1/2. Behavior match chỉ là diagnostic `30/40`, không
  bổ sung metric nghiên cứu ngoài phạm vi Tầng 2/3 đã chốt.
