# T78I — Router và requested scope, 02/10/2026

## Thay đổi

`workflow/routing.py` định nghĩa phân loại bằng cấu trúc bằng chứng cần tìm:
tra cứu độc lập/đối chiếu trực tiếp → Hybrid; nối căn cứ phụ thuộc nhau →
Hierarchy. Multi-hop có thể trong một văn bản hoặc không có cá nhân. Danh sách
điều kiện/ngoại lệ trực tiếp và phép tính một công thức không tự ép Hierarchy.
Câu nhiều ý có một yêu cầu multi-hop dùng Hierarchy cho toàn câu.

Giữ typed JSON route/confidence/reason, confidence threshold 0.6, decision LLM
non-thinking/temperature=0, một router call và fallback Hierarchy-only. Confidence
là self-report, không phải xác suất được calibration. Không classifier từ khóa,
hardcode câu/đáp án/Điều luật, thêm trường API hoặc đổi generator/verifier.

`workflow/question_scope.py` đọc requested documents riêng với applicability:
cohort/context không làm mất document được nêu rõ để đối chiếu. Bỏ mốc cohort/
nhập học khỏi việc nhận danh sách năm nguồn, hợp nhất tham chiếu quyết định và
năm quy chế trong cùng câu. Phân tích lại normalized context giữ cùng scope.
Không đổi thuật toán legal applicability theo cohort, nguồn PDF hoặc nội dung nguồn.

ADR-0044, intent, spec v0.21.0, package README, plan/todo và changelog ghi policy.
Các đoạn README evaluation legacy được đánh dấu rõ, không coi là flow online.
Code save points trên branch `fix/restore-adaptive-hybrid`: `b186618` (scope)
và `591cd79` (router). Không merge/push hoặc đổi tag release v0.1.0.

## Verification

- RED trước fix: 10 test thất bại, 16 pass; chứng minh mất requested document
  khi có cohort/context, trộn năm nhập học, mất tham chiếu hỗn hợp và thiếu
  prompt contract mới.
- GREEN focused: 33 pass (scope/router/dispatch/route-pilot).
- Integration bổ sung: 6 dispatch tests pass; cả hai lựa chọn LLM truyền đủ
  scope qua clarification/router tới retrieval, kể cả escalation của Hybrid.
- Ruff `packages apps/api`: PASS.
- Strict mypy Python 3.12: PASS, 150 source files.
- Một test wording tiếng Việt bắt được "Chỉ trả" thay vì "Chỉ trả về"; sửa
  prompt, không nới assertion. Focused prompt/Vietnamese contract cuối: 13 pass.
- Full cuối: `uv run --locked --offline pytest -q --basetemp=tmp/t78i-full-final -p no:cacheprovider`
  → **745 passed**, 95,69 s; một warning Starlette/httpx đã có.
- `git diff --check`: PASS. Không sửa/skip/xóa test cũ để làm suite xanh.

T78I **IMPLEMENTED_AND_OFFLINE_VERIFIED**; full suite bao gồm các test API,
không phải chấm model live hay một lần browser E2E mới. Không thay frontend/API schema.

## Giới hạn và bước tiếp theo

Không gọi API thật, không đọc `.env`, không dùng 200 gold/candidate để tune,
không đổi model/vector/Tree/Graph/Mapping hoặc sửa baseline ngoài repo. Tests prompt/fake chỉ
kiểm instruction contract và code orchestration, không đo khả năng hiểu câu hỏi
của DeepSeek. Chưa công bố router accuracy, Macro-F1 hay chất lượng answer mới.

T78G vẫn cần development acceptance độc lập: câu ngắn phức tạp, câu dài đơn
giản, nhiều văn bản độc lập, phụ thuộc xuyên văn bản, multi-hop trong một văn bản,
tình huống một điều kiện, tính toán một công thức và tính toán nhiều quy định,
câu nhiều ý/mixed-domain và paraphrase. Expected route theo policy cần được duyệt
trước khi gọi model; không truyền nhãn cho router. Lưu confusion/support từng
lớp, Route Macro-F1, fallback rate, scope errors và latency/token. Gold held-out
không dùng để lựa chọn prompt/threshold. Rerank/cleanup T78G/H không đóng ở đây.

Scope vẫn là heuristic theo corpus khóa, không chứng minh hiểu hết cách diễn đạt
thời gian hoặc tự giải quyết mọi mâu thuẫn context. Final answer vẫn phải vượt
các gate evidence/citation/applicability/semantic của workflow như trước.
