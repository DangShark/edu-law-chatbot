# T113 — Guard tính toán: tra cứu khác tính số mới

Ngày: 10/10/2026. Phạm vi: sửa xác định dùng chung trong `rag_engine`, không
đổi router/retriever, corpus, model/provider, prompt, budget hoặc scorer.

## Nguyên nhân và cách sửa

Predicate cũ thấy từ `GPA`, `tỷ lệ`, `phần trăm` hoặc `tính` và hai con số không
phải năm là bắt buộc `Phép tính:`. Điều này nhầm dữ kiện GPA có sẵn, câu hỏi công
thức và đối chiếu ngưỡng với yêu cầu tạo một giá trị số mới. Đồng thời nó bỏ sót
yêu cầu tính với số liệu chỉ có trong evidence.

`workflow/arithmetic.py` nay kiểm hai loại tín hiệu:

- Yêu cầu tính tường minh như tính GPA/tổng/hiệu/thời hạn, số tín chỉ còn thiếu
  hoặc tỷ lệ từ hai lượng đã cho. Cách/công thức/quy tắc tính không tự bắt buộc
  ví dụ số; một vế tra cứu không che yêu cầu tính riêng ở vế sau.
- Nhận định GPA/số tín chỉ còn thiếu chứa kết quả mới không có trong câu hỏi hay
  evidence **của chính citation được dẫn**. Vẫn yêu cầu bước tính ngay cả khi câu
  hỏi không dùng động từ “tính”.

Không còn quy tắc `GPA + hai con số`; không chứa case ID, đáp án hay số điều luật
trong runtime policy. Mọi claim có nhãn `Phép tính:` vẫn được kiểm, dù câu hỏi
chỉ là tra cứu: AST allowlist, Fraction/Decimal exact, đầu vào có nguồn, phép
chia hợp lệ, ngưỡng độ phức tạp, quy tắc làm tròn/tie và đối chiếu kết luận.
Parser kết quả `1.5/2` dùng Decimal/Fraction thay `int("1.5")`, tránh ValueError
và vẫn so sánh chính xác. Không dùng float để xác nhận kết quả.

## Ranh giới bảo đảm

Đây là guard cú pháp/số học có chủ đích bảo thủ, **không** phải bộ hiểu mọi cách
diễn đạt tiếng Việt. Việc một lượng xuất hiện ở nguồn chỉ chứng minh số đó có
trong nguồn, không chứng minh đúng loại tín chỉ, đơn vị, trọng số hoặc đúng quy
chế. Generator/semantic verifier vẫn kiểm các ý này và suy luận ngầm (ví dụ một
ngoại lệ có cần tính tỷ lệ hay không). Không đòi phép tính khi không có tín hiệu
nêu trên không đồng nghĩa PASS; semantic verdict vẫn có thể FAIL và repair vẫn
có giới hạn. Chưa thêm typed per-result derivation/coverage contract cho mọi vế.

Không thêm LLM call phân loại phép tính, không disable toàn bộ guard, không gọi
API hoặc rejudge để chọn sửa chữa có điểm cao hơn. Shared verifier phục vụ cả
Hybrid/Hierarchy và các common-workflow baseline; adapter B1/B3 còn ở T115.

## Tái hiện và kiểm chứng

- RED ban đầu: 17 failed/31 passed; thêm hai biên lookup tỷ trọng/không yêu cầu
  tính, rồi hai trường hợp kết quả số mới; đều tái hiện trước sửa tương ứng.
- 38 test cases mới, gồm biến đổi số/paraphrase, tính thật/lookup, đầu vào trong
  evidence, kết quả phân số, giữ chặn phép tính sai và semantic FAIL.
- Focused arithmetic/verifier/production dispatch: **89 PASS**. Hai nhánh thật
  qua router fake → retrieval → generator → verifier → ANSWER, không arithmetic
  repair giả; đây là kiểm wiring, không phải độ đúng pháp lý của model.
- Replay xác định trên 9 bản nháp T104 (090/094/295 × ba phương pháp): lỗi
  `CALCULATION_MISSING` cũ không còn ở guard mới. Chỉ replay arithmetic, **không**
  tuyên bố bản nháp đúng hoặc chấm lại Strict. Hash `cases.jsonl` trước/sau giữ
  `8b9c30d76c68355919acfe068d159e4797cf2d3b11ae1ca480ce458a8bc82012`.
- Full root regression: **1.341 PASS**, 1 warning Starlette/httpx có từ trước,
  243,35 giây. Ruff PASS; strict mypy Python 3.12 PASS (175 source files).
- Mutation đảo phủ định ở điều kiện phân biệt lookup/request: **11 tests FAIL**;
  khôi phục source đúng SHA-256 trước mutation
  `fa5a2a63e987e53ed095cf6426476f1726730897de79b84da6ae5935ff83dda1`,
  rồi focused **89 PASS**. Không skip/xóa test hay hạ kiểm số học để đạt PASS.
- Hai parameter của test GPA/cohort cũ được đổi kỳ vọng sang không bắt phép
  tính: test chống crash giữ nguyên input, nhưng kỳ vọng cũ chính là heuristic
  T113 yêu cầu bỏ. Các test tính thật/sai số/nguồn/làm tròn vẫn giữ và PASS.

Lệnh (không đọc `.env`, không network/model API):

```powershell
$env:UV_CACHE_DIR='D:\edu-law-chatbot\tmp\uv-cache'
New-Item -ItemType Directory -Path tmp/t113 -Force | Out-Null
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_arithmetic.py packages/rag_engine/tests/workflow/test_verification.py packages/rag_engine/tests/workflow/test_hybrid_dispatch.py -q -p no:cacheprovider
uv run --locked --offline pytest -q --basetemp=tmp/t113/pytest-final-v1 -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Receipt cũ T104 và T110 protocol giữ nguyên; chạy đo mới phải khóa hash code/
prompt/config tương ứng. Chưa có metric accuracy/latency/cost mới hoặc bằng chứng
Adaptive vượt baseline. Việc kế tiếp theo todo là T114 clarification.
