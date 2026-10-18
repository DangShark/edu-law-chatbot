# T109 — source selection và rule review: chưa đạt readiness

Ngày 11/10/2026. Trạng thái **DEVELOPMENT_ONLY / NOT_READY**.
Không đóng T109, T109C3-B/C hoặc checkpoint C1. Smoke có cấu trúc không phải
legal accuracy; các câu này đã dùng phát triển, không phải held-out benchmark.

## Đã triển khai và kiểm kỹ thuật

- [ADR-0066](../decisions/0066-source-selection-and-rule-review-development.md):
  chọn nguyên Evidence từ pool của từng văn bản; ownership, quote và quota kiểm
  server-side. Không tạo nguồn/đáp án theo candidate ID, không đổi dense/BM25/RRF.
- [ADR-0067](../decisions/0067-server-owned-source-witnesses-development.md):
  model chỉ chọn node IDs và source indices trong whitelist; server sở hữu text,
  citation và metadata. Source index của mỗi claim bắt đầu 0 và không dùng
  nguồn của claim khác. Phép tính inline được kiểm exact, không nới số học.
- [ADR-0068](../decisions/0068-bounded-source-scanning-and-isolated-rule-review.md):
  quét mọi batch nhỏ, giữ tất cả nominees nếu vừa quota, rồi mới consolidation
  nếu vượt quota. Kiểm riêng từng claim, giữ holistic audit toàn bản nháp.
  Review feedback riêng tư được coi là phản biện không tin cậy, không là đáp án.
- Focus sau native BookRAG là opt-in; giữ candidate IDs/graph trace, không thay
  BookRAG bằng Hybrid. Generator/verifier flags dùng chung cả bốn phương pháp;
  native baselines không dùng selector của Adaptive hoặc fallback sang BookRAG.
- Sửa thứ tự khi còn pending clarification: grounded review trước answer focus.
  Nếu cần hỏi lại thì dừng trước focus/generation; nếu resolved thì focus một lần.
  Hybrid cũng hoãn literal narrowing/answer byte packing trong boundary này,
  không làm mất nguồn cần review trước khi biết câu hỏi có trả lời được không.
  Answer budget vẫn giữ nguyên sau clarification. Default profile không đổi.
- Giữ compatibility của legacy evaluation override với tham số defer mới.

Tất cả profile trên **mặc định tắt**. Entry point web hiện tại không tự bật
`development_source_review=True`; không tự thêm env flag hoặc promote từ tests.

## Live EmpirioLabs: giữ cả các lượt thất bại

Qwen `qwen3-5-4b`, temperature 0, thinking false, web search false. Không forced
route, reference answer trong prompt hoặc whole-case retry. Các version có code/
schema khác nhau, receipt và journal riêng; không ghi đè hoặc reset cap cũ.

| Version | Câu đã chạy | Calls | Total tokens | Kết quả |
|---|---:|---:|---:|---|
| v3 | 7 | 27 | 307831 | Lỗi quote/ID contract, abstention sai và clarification cần rà nghĩa. |
| v4 | 7 | 40 | 517783 | ID-only không đủ: verifier nhầm source indices và còn sai ngoại lệ/ngưỡng. |
| v5 | 4/7 | 58 | 400892 | Scan tìm được nguồn nhưng consolidation bỏ lại; còn sai suy luận. Dừng sau provider output failure; ba câu NOT_RUN. |
| v6 | 7 | 125 | 457359 | Giảm context cho tình huống nhưng grounded controls vẫn chưa đạt; focus trước clarification gây regression. |
| v7 boundary | 1 | 4 | 19389 | Trả CLARIFICATION trước focus; không gọi generation/verifier. Chỉ xác nhận lát boundary. |

Cap v3/v4 là 40 mỗi batch; v5/v6 là 40 **mỗi case** theo ADR-0068, serial.
Cap không biểu thị lượng calls khuyến nghị cho production. V5 có một inference
`PROVIDER_OUTPUT_ERROR` trong case exact-boundary; journal giữ lỗi dù case sau
repair trả ABSTENTION. Không phân loại nhầm thành transport timeout.
Tiền phí **UNKNOWN**, chưa khóa đơn giá; không suy ra từ token count.

Các artifact riêng tư ở `tmp/t109c-live-20261011-v3-*` đến `v6-*`, gồm frozen
input/config/source hashes, `attempts.jsonl`, workflow runs và model role I/O.
V7 ở `tmp/t109c-live-20261011-v7-clarification-boundary/`. Không có key/header
hoặc raw transport exception trong receipt. Những file này không được commit.

### V6: các controls không bị loại khỏi báo cáo

| Control | Public output | Calls / tokens | Vấn đề còn lại |
|---|---|---:|---|
| `pilot-008` | ABSTENTION | 33 / 150795 | Nominees có nguồn định nghĩa 2022 nhưng vượt quota; consolidation bỏ nguồn đó. |
| `pilot-017` | ABSTENTION | 16 / 38953 | Có nguồn ngưỡng và ngoại lệ; bản nháp/repair vẫn áp dụng sai và thiếu citation tiền đề. |
| `pilot-019` | ERROR | 17 / 45438 | Focus trước clarification mất nguồn cần review. V7 đã sửa riêng lỗi thứ tự. |
| `scenario-exact-five-percent` | ABSTENTION | 17 / 40023 | Chọn điều về thuộc tính gần nhau; generator/verifier vẫn nhầm kết luận hoặc điều kiện ngay ngưỡng. |
| `personal-missing-applicability` | CLARIFICATION | 14 / 25847 | Loại response đúng hướng; chưa xác nhận đủ mọi thông tin tối thiểu. |
| `general-improvement-lookup` | ABSTENTION | 26 / 153955 | Tra cứu vẫn bị chặn ở review; không phải grounded PASS. |
| `offscope-control` | GENERAL_ANSWER | 2 / 2348 | Từ chối ngoài phạm vi; không dùng output này chứng minh chất lượng legal QA. |

V7 `pilot-019`: 13.962s, 4 calls, 19389 tokens, reasoning tokens 0. Public hỏi
học kỳ hiện tại, không đưa ra kết luận cá nhân. Đây là **boundary confirmation**,
không chứng minh đã hỏi đủ quy chế/khóa/tiêu chí và các dữ kiện phụ thuộc tiêu chí.
V7 không chạy lại sáu controls khác và được freeze trước sửa thêm Hybrid packing.

### Fixed-stage diagnostics: chưa có cách prompt đơn giản đạt gate

- Giữ nguyên saved input/schema, rút gọn system prompt: ba calls; hai generation
  vẫn sai hoặc mâu thuẫn, verifier vẫn bác phép so ngưỡng hợp lệ.
- Thử schema property order với cùng payload/prompt: ba calls; hai generation
  không sửa được. Verifier đối chiếu đúng phép so nhưng cho qua cả tiền đề hạng
  hiện tại chưa được nguồn được dẫn chứng minh. **Không coi là control PASS.**
- Artifact: `tmp/t109-fixed-compact-diagnose-20261011-v1/` và
  `tmp/t109-fixed-order-diagnose-20261011-v1/`; không promote prompt/schema thử.
  Hai runner này không lưu usage telemetry đầy đủ, nên không gán token/cost.

Các kết quả này không chứng minh model không thể giải bài hoặc provider sai.
Chúng cho thấy chỉ rút prompt/đổi thứ tự JSON chưa đủ trên các inputs đã thử.

## Verification

Independent synthetic tests RED trước code cho selector, indexed rule witnesses,
scan, per-claim isolation, quota preservation và common baseline contracts.
Boundary full-workflow: RED6FAIL → GREEN; bổ sung Hybrid byte-loss controls:
RED2FAIL/6PASS → GREEN8PASS. Các fixtures không lấy đáp án từ benchmark.

Latest focused run: 37PASS. Final root: **1726PASS/1warning, 96.64s** sau hai
Hybrid controls và signature compatibility fix. Ruff PASS; mypy PASS cho 186
source files. Root trước đó1724PASS là receipt lịch sử riêng, không thay run cuối.
Warning duy nhất là Starlette/httpx deprecation; không suppress hoặc skip test.

Mutation kiểm guards bằng monkeypatch trong process riêng: quote/source/index,
semantic shape và quota mutants làm tests thất bại; không ghi mutant vào source.
Unit/mutation tests kiểm phần mềm, không chứng minh LLM có semantic accuracy.

Bundle verify PASS: 1513 tree nodes, 1475 provisions, 3667 graph nodes,
2726 semantic edges. Không sửa corpus, graph/tree/mapping, embedding/index,
gold hoặc scorer. Protected SHA-256 không đổi:

- Gold300: `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
- T109B summary: `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.

## Web và promotion

Web/SSE T109B cũ có receipt riêng; không dùng nó làm chứng nhận profile mới.
Lượt này không có Chrome DevTools browser được cấu hình và computer-use inventory
trả apps/browsers rỗng. Không có new-profile browser PASS hoặc screenshot.
Next test server port3003 đã dừng; không khởi chạy backend8013.

**Gate còn mở:** source preservation trên controls, quy tắc–dữ kiện–ngoại lệ
và false-abstention; completeness khi có section thiếu căn cứ; full-workflow
confirmation và web profile đã đạt. Không mở T116/T117 hoặc sửa ngưỡng chấm.

Không tiếp tục thêm prompt/calls và coi đó là cải thiện khi chưa đo. Bước kế tiếp
cần chọn một thử nghiệm cơ chế có giới hạn: rule/fact representation có kiểm
server-side hoặc thay decoding policy có approval và protocol mới; giữ cùng
generator/verifier cho baseline. Không tự bật thinking, đổi model hoặc finetune.

### Đề xuất cần duyệt, chưa thực hiện

**Cập nhật tiếp nối:** user đã duyệt và diagnostic đã được thực hiện theo
ADR-0069; [receipt T109D](t109-bounded-thinking-20261011.md). Nội dung bên dưới
là đề xuất lịch sử trước approval, không là trạng thái hiện hành. Default vẫn
OFF vì negative/error gates chưa đạt; không sửa kết quả v3–v7 bên trên.

Kiểm lại [tài liệu model chính thức](https://docs.empiriolabs.ai/models/qwen3-5-4b)
ngày11/10: provider có `enable_thinking` và `thinking_budget` từ1024tokens.
Đề xuất fixed-input paired diagnostic với cùng Qwen4B/context/prompt/schema,
thử thinking budget1024 chỉ ở generation/rule review DEEP; router/FAST vẫn tắt.
Ghi reasoning/final output và usage riêng, không public reasoning hoặc sửa JSON.
Không mặc định thinking làm đúng hơn; cần correct/incorrect/near-topic controls,
bounded calls và protocol/ADR mới nếu user duyệt. Chưa gọi inference thinking,
chưa thay `Literal[False]` trong client hoặc decoding baseline đã khóa.
