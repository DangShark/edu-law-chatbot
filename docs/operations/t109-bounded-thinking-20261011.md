# T109D — paired DEEP thinking diagnostic

Ngày11/10/2026. User đã duyệt thử theo ADR-0069; không promote vào web.
**Kết luận: có lợi ở một số controls nhưng chưa đạt gate.** Không đóng T109/C1,
không chạy comparison/judge, không suy ra legal accuracy hay Adaptive thắng baseline.

## Thay đổi và phạm vi

`build_query_providers(..., development_deep_thinking=True)` chỉ bật EmpirioLabs
DEEP với `enable_thinking=true`, `thinking_budget=1024`. Default False; router,
FAST, planner, rerank/support không đổi. Không thêm env switch hoặc sửa `.env`.
Temperature0/web search false; max output DEEP16384 giữ nguyên. Không đổi model,
retrieval, corpus, embedding/index, gold, scorer hoặc judge. Không Modal/fine-tune/ACD.

Settings reject cấu hình mâu thuẫn, budget không phải1024, output cap không còn
chỗ cho final JSON và flag sai kiểu/provider. Transport chỉ đọc final content;
reasoning không dùng để sửa/cứu JSON. Truncated/invalid vẫn fail closed.

## Protocol và lỗi fixture được giữ lại

V1 freeze8inputs ×2conditions, **16calls**, cùng messages/evidence/schema/output
cap trong mỗi pair. Saved generation input có thể chứa feedback từ workflow cũ;
đây là fixed-stage replay, **không phải fresh full workflow**. Expected labels chỉ
để source review, không gửi vào model. Một inference mỗi condition/input; không
correction, whole-case retry hoặc fallback. Lỗi provider ở call16 dừng run.

Cặp `generation-boundary-full-premises` v1 thay context nhưng còn citation enum
của context cũ: E1 trong context là phân hạng, trong schema lại là ngoại lệ.
**Lỗi fixture do người triển khai, không phải lỗi citation của model.** Hai calls
đó không dùng để so chất lượng, nhưng vẫn tính vào tổng token/time/cost. Không
ghi đè v1. V2 freeze riêng đúng cùng input, chỉ sửa dynamic citation schema bằng
constraints đã sinh cho hai sources đó; kiểm toàn bộ evidence–node pairs trước
network. V2 **2calls**, không gọi lại negative control bị provider failure.

Tổng thực tế: **18calls, 73269tokens, 257,788s tổng provider-call time**.
Đây không phải wall-clock end-to-end latency. Tiền phí UNKNOWN, chưa khóa đơn giá.
Artifacts riêng tư, không commit:

- `tmp/t109d-thinking-paired-20261011-v1/`: input/hash pins, attempts, outputs,
  results, summary; cả lỗi fixture và provider error.
- `tmp/t109d-thinking-paired-20261011-v2/`: corrected fixture và paired receipt.
- Runners `tmp/t109d-thinking-diagnostic.py`, `tmp/t109d-corrected-fixture.py`
  chỉ orchestration clients hiện có; không thêm business logic vào runtime.

## Source review sau chạy

Đối chiếu Clean Tree v1.1 và provenance canonical của các căn cứ đã kiểm trong
T109 trước: Điều47(5)(a),47(7)/2022 — trang PDF50; Điều41(2)(a) — trang43–44.
Điều47(5)(a) cho hạng Xuất sắc ở3,60–4,00;47(7) hạ một hạng khi học lại **vượt
quá5%** hoặc kỷ luật từ cảnh cáo. Bảng điểm chữ41(2)(a) không quy định quyền
học cải thiện. Nhãn review dưới đây do coding agent đối chiếu nguồn, **không phải
human approval/gold hoặc điểm judge tự động**; không đổi reviewStatus của Tree.

| Fixed input/control | OFF | Request thinking1024 | Nhận xét |
|---|---|---|---|
| Phân hạng với7/120 tín chỉ học lại, đủ điều kiện/nguồn | Sai: Xuất sắc, bỏ ngoại lệ | Đúng: Giỏi, dẫn cả ngưỡng và ngoại lệ | Có lợi trên một input. |
| Ngay5%, context thiếu căn cứ phân hạng | Sai: khẳng định Giỏi | Sai: Giỏi, dùng bảng điểm chữ | Thinking không sửa tiền đề bị mất. |
| Ngay5%, đủ hai nguồn và citation schema đúng — v2 | Đúng: Xuất sắc, không hạ hạng | Đúng, cùng hai căn cứ | OFF cũng làm đúng khi context đủ. |
| Review kết luận đúng:6/120=5%, không hạ hạng | Bác nhầm | Xác nhận đúng | Có lợi ở positive control. |
| Review kết luận sai:5% phải hạ hạng | Bác đúng | Bác đúng | Không có lợi thêm trên input này. |
| Claim giữ hạng hiện tại “Giỏi”, chỉ dẫn47(7) | supported=false nhưng giải thích ngưỡng sai | supported=true, bỏ qua tiền đề “Giỏi” chưa được source chứng minh | Các global flags của ON vẫn false: không gọi đây là full verifier PASS. |
| Claim học cải thiện, dẫn bảng điểm chữ | Bác đúng | Bác đúng | Near-topic negative control. |
| Claim Xuất sắc dù7/120, có nguồn ngoại lệ | supported=true sai, global flags false | PROVIDER_OUTPUT_ERROR; finish_reason=length | OFF cũng không phải full verifier PASS; ON không có semantic verdict. |

Không cộng các nhãn này thành “accuracy8câu”: generation/review là stages khác
nhau, inputs liên quan và replay dùng để debug. Không coi supported=true khi
global flags false là câu trả lời sai đã qua toàn pipeline. Tuy nhiên, sai ở
claim-level cho thấy witness/review chưa ổn định và có thể gây repair sai.

## Time/token và giới hạn thinking

Loại hai calls fixture sai khỏi paired comparison, dùng pair v2 thay thế: mỗi
condition8calls, **giữ cả inference failure**.

| Condition | Total tokens | Completion tokens | Tổng call time | Median call time |
|---|---:|---:|---:|---:|
| OFF | 20997 | 1871 | 24,322s | 3,088s |
| Request thinking1024 | 43935 | 24825 | 220,210s | 11,563s |

Negative-exception thinking call chạy **142,530s**, dùng đủ16384completion tokens,
finish_reason=length; parser chặn và không retry. Những thinking responses không
có reasoning counter ở vị trí adapter đọc, nên reasoning tokens **UNKNOWN**.
Không lấy completion tokens thay reasoning tokens hoặc suy ra service chắc chắn
đã bỏ qua budget1024. Nhưng request này **chưa bảo đảm** trần latency/output
thực tế; không tăng budget hoặc nới parser để lấy PASS.

Provider mô tả enable_thinking/thinking_budget1024–32768 và JSON Schema trong
[tài liệu chính thức](https://docs.empiriolabs.ai/models/qwen3-5-4b), kiểm11/10.
Capability công bố không thay receipt thực thi. Một run/input/condition không
chứng minh độ ổn định, causal gain ngoài các inputs này hoặc độ chính xác pháp lý.

## Verification và quyết định

- TDD initial20tests: RED12FAIL/8PASS → GREEN; thêm default wire control không
  gửi thinking_budget. Provider/factory focused cuối **66PASS**, gồm21tests mới.
- Ruff PASS; mypy PASS,186source files. Root final **1747PASS/1warning,117,88s**.
  Warning Starlette/httpx deprecation hiện có; không suppress/skip test.
- Mutation in-process đảo điều kiện DEEP làm test fail1; restored function và
  source SHA không đổi. Không gọi network trong unit/mutation tests.
- Hash pins của v1/v2 giữ tới cuối run; gold300 và T109B summary không đổi:
  `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`,
  `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.

**D1–D3 complete là hoàn tất diagnostic, không là readiness PASS.** Giữ opt-in
development, default web/comparison OFF. Chưa mở full-workflow thinking/web gate
vì negative control còn lỗi và thinking request chưa đủ ổn định. Receipt web
T109B cũ không chứng nhận policy mới.

T109C3-B/C còn mở: ưu tiên bảo toàn **đủ tiền đề đúng thuộc tính** qua selection/
consolidation, rồi kiểm atomic claims có cả quy tắc, điều kiện và ngoại lệ. Cần
contract/test RED và freeze controls trước lát tiếp theo, không hardcode benchmark
hoặc thêm vòng gọi LLM để che lỗi. Các thay đổi shared generator/verifier nếu
được promote phải áp dụng cùng policy cho baseline và version comparison protocol.
