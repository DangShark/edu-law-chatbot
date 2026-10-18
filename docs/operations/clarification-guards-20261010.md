# T114 — Làm rõ dữ kiện cá nhân sau truy xuất

Ngày: 10/10/2026. Phạm vi: clarification dùng chung trong `rag_engine`; không
đổi LLM router, Hybrid/BookRAG retrieval, corpus, encoder/index, model/provider,
temperature, budgets hoặc scorer. Không đọc `.env`, không gọi live API/Modal.

## Nguyên nhân đã kiểm chứng

1. `regulatoryLookup` nhận diện **chủ đề**, nhưng shortcut kết hợp một pattern
   cá nhân quá hẹp lại được dùng để bỏ qua phân tích clarification. Các cách hỏi
   “có bị/có phải”, chủ thể SV B/C, xuống dòng hoặc câu dài có thể bị bỏ qua.
   Saved T104 có câu cá nhân đi qua clarification gần như tức thời rồi abstain;
   đây là chẩn đoán phát triển, không phải nhãn mới hoặc kết quả chấm lại.
2. Prompt coi giải thích có điều kiện là hữu ích nhưng chưa ràng buộc đủ với
   **ý thực sự được hỏi**. Liệt kê điều kiện chung chưa xác định không tự giải
   quyết yêu cầu kết luận cho một cá nhân. Quyết định của LLM vẫn cần đo riêng.
3. `normalizedContext` nhận giá trị SUBJECT/PROGRAM/PERIOD do model tự điền khi
   context user chưa có. Một integration test cũ cũng nhận chương trình không
   xuất hiện trong câu hỏi. Điều này có thể biến suy đoán thành dữ kiện áp dụng.

## Các lát sửa

- A/B/C: sửa **tín hiệu pre-gate hiện có**, không thêm quy tắc route/packing theo
  case. Chủ thể cá nhân + yêu cầu khả năng/kết quả đưa câu hỏi qua LLM phân tích;
  tín hiệu này không tự bắt buộc hỏi lại. Câu tra cứu rõ ràng vẫn giữ fast path.
  Không chứa case ID, đáp án, ngưỡng GPA hoặc số điều luật trong policy.
- Hai prompt tiếng Việt phân biệt tra cứu, xét riêng điều kiện và kết luận cá
  nhân; không yêu cầu toàn hồ sơ, không giả định dữ kiện chưa nêu đã đạt. Một
  dữ kiện đủ bác bỏ điều kiện bắt buộc có thể trả lời ý đó mà không hỏi phần dư.
  Requirement phải giải thích slot có thể làm đổi ý nào và dẫn quote nhìn thấy.
- Grounded review nhận `documentScope` độc lập với context cohort/applicability.
  Hỏi cả ba bản không bị thu hẹp thành bản của cohort chỉ vì người dùng nêu khóa.
- D: giá trị SUBJECT/PROGRAM/PERIOD mới chỉ được đưa vào context nếu là cụm từ
  nhìn thấy trong câu hỏi, sau NFC/hoa thường/khoảng trắng và kiểm biên từ. Giá
  trị không có thì giữ unknown, không biến thành lỗi thiếu corpus. Context user
  vẫn thắng; DOCUMENT/ADMISSION_YEAR/COHORT vẫn do scope analyzer xác định.
  Output sai schema (kể cả chuỗi chỉ khoảng trắng), known-and-missing hoặc
  requirement không có nguồn vẫn là provider output error, không được hợp thức hóa.

Giữ flow ADR-0054: pending không chặn retrieval; chỉ khi pending.required và có
evidence mới gọi grounded review. Không có evidence thì workflow abstain; không
dùng ký ức model để dựng yêu cầu hỏi lại. Không đổi public API hoặc schema sáu slot.

## Ranh giới bảo đảm

Pattern là hint hữu hạn, không phải bộ phân loại mọi cách hỏi tiếng Việt. Câu
ngôi thứ ba không dùng nhãn SV/chủ thể nhận diện được hoặc cách hỏi ngầm vẫn có
thể bị bỏ sót. Nếu pre-LLM trả required=false thì hiện chưa có grounded review
thứ hai; không thêm một call cho mọi câu trong lát này.

Literal appearance ngăn model tự tạo giá trị không có, **không chứng minh** cụm
từ đó là dữ kiện khẳng định của người dùng: phủ định, ví dụ, nhiều người hoặc
nhiều chương trình vẫn cần LLM hiểu đúng. Quote/node existence cũng không chứng
minh slot thực sự cần cho kết luận. Prompt mới và fake fixtures không phải
bằng chứng Qwen đã giải quyết lỗi ngữ nghĩa của T104.

Schema chỉ có SUBJECT/PROGRAM/DOCUMENT/COHORT/ADMISSION_YEAR/PERIOD. Chưa có
GPA, số tín chỉ F hoặc chuẩn đầu ra làm slot công khai; không gán chúng vào
PROGRAM/SUBJECT. Các fact này còn trong question để generator/verifier xử lý.
Muốn hỗ trợ hỏi lại có kiểu cho chúng cần duyệt thay đổi contract và kiểm API/UI;
T114 không tuyên bố đã bao phủ mọi loại dữ kiện cá nhân.

Sửa dùng chung cho hai nhánh và các forced common-workflow variants. Wiring B1/B3
theo provider mới còn ở T115; không suy ra baseline ngoài workspace đã được sửa.

## Tái hiện và verification

- RED shortcut: **9 FAIL/22 PASS**, trước thay đổi hint. Ca mới dùng đổi GPA,
  chủ thể B/C, ngôi thứ nhất/thứ ba, câu dài/xuống dòng; không runtime gold lookup.
- RED normalization: **3 FAIL/35 PASS**, model tự tạo từng slot khi user không nêu.
- **33 test cases mới**: intent/context/scope, sáu known slots, literal/Unicode/
  whitespace/biên từ và production retrieval-first ở cả hai nhánh. Workflow
  regression bản cuối: **371 PASS**. Ruff PASS; mypy Python3.12 **175 files PASS**.
- Hai kỳ vọng cũ được sửa có lý do: câu hỏi kết quả cá nhân được phép có pending
  (vẫn cần căn cứ sau retrieval); test chương trình giữ assertion extraction nhưng
  thêm đúng tên chương trình vào input thay vì kiểm việc nhận một dữ kiện bịa.
- Mutation đảo hint: **31 FAIL**; restore đúng SHA-256
  `431c620a297e04d525a2a71ba7c308384363a2b37bd7bdcd106e70373536ec00`.
  Mutation đảo literal filter: **9 FAIL**; restore đúng SHA-256
  `82b8eb46097688652685eda37e045463065d9707bc3ae07ebb2061475626f5cf`.
  Sau restore, workflow regression PASS; không skip/xóa test hoặc nới schema.
- Root regression sau A/B/C: **1.362 PASS**, 1 warning Starlette/httpx đã có,
  201,41 giây. Root bản cuối sau D: **1.374 PASS**, cùng 1 warning có từ trước,
  170,30 giây; không lấy receipt A/B/C thay kiểm bản cuối.
- Hash saved T104 `tmp/t104/answers-v1/cases.jsonl` giữ
  `8b9c30d76c68355919acfe068d159e4797cf2d3b11ae1ca480ce458a8bc82012`.
  Không sửa outputs/scores cũ hoặc chọn lại mẫu theo kết quả thắng.

```powershell
$env:UV_CACHE_DIR='D:\edu-law-chatbot\tmp\uv-cache'
New-Item -ItemType Directory -Path tmp/t114 -Force | Out-Null
uv run --locked --offline pytest packages/rag_engine/tests/workflow -q -p no:cacheprovider
uv run --locked --offline pytest -q --basetemp=tmp/t114/pytest-final-v2 -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Không có accuracy/latency/cost live mới, chưa chứng minh Adaptive vượt baseline.
T109 schema/web smoke và C2 fixed-context diagnostic cần receipt mới theo hash
code/prompt hiện hành; không chấm lại T104 để gọi đây là held-out improvement.
