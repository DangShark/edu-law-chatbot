# T117B2c — sửa shared contract và kiểm live bốn câu

Ngày 13/10/2026. Người dùng duyệt sửa code, rồi duyệt bốn live controls với tối
đa 128 Qwen calls/32 mỗi câu, temperature 0/thinking OFF/no judge. Không chạy lại
v5 hoặc R1; không chỉnh gold, rubric, ngưỡng, model hoặc retrieval để lấy PASS.

## Kết luận

**Implementation/offline hoàn tất; live technical controls 4/4 PASS, chất lượng
chưa đạt.** Bỏ được lỗi model tự gán claim indices và không còn kết luận sai
“không cảnh báo trong cả ba quy chế” ở reproduction thiếu dữ kiện. Tuy nhiên,
hai đáp án mới vẫn sai phạm vi/chủ thể quy định dù verifier PASS. Không mở batch
200, không đóng T109/T116 hoặc kết luận Adaptive vượt baseline.

## Thay đổi tổng quát

- Runtime dùng server-owned document coverage, độc lập các R1 flags: model khai
  status/missing information; server tính claim indices từ canonical citations.
- Pending chưa giải quyết không được bỏ bằng boolean đơn lẻ. Release có loại,
  lý do và literal source anchors; decisive fact còn cần caller quote. Node con
  kiểm excerpt/document/page, không mượn quote của sibling.
- Conditional answer truyền qua generation đầu/repair/verifier. Schema, parser
  và local verifier đều chặn unconditional/flat draft vượt contract.
- Common profile v3 áp dụng cùng policy cho bốn methods, giữ Hybrid/Hierarchy,
  model, decoding, budgets và experimental reviewers OFF. Không hardcode câu,
  đáp án, GPA, năm hoặc case ID vào online logic.

[Contract](../specs/shared-answer-contract-v3.md),
[ADR-0083](../decisions/0083-shared-coverage-and-answerability-contract.md).
Constructor standalone giữ legacy defaults để replay; runtime chuẩn bật policy
mới. Các bản v5 frozen cũ không tương thích profile mới một cách có chủ đích;
không cập nhật ngược manifest hoặc biến lịch sử FAIL thành PASS.

## Verification offline

Independent tests được viết trước code; RED phát hiện bare release và mất
conditional propagation. Negative child ownership có 2 FAIL trước guard mới.
Mutation đảo document ownership làm 1 test FAIL; restore đúng SHA-256
`cf1054081fb80e78591789eed863cf42cccb3548cfff478e234fc1e50f41727d`.

- Focused mới: **51 PASS**, gồm both-branch integration/native parity/budget
  128/32/reservation/error denominators và source ownership.
- Root: **2.210 PASS**, 1 warning Starlette/httpx hiện có, 125,47 giây.
- `ruff check packages apps/api`: PASS.
- `mypy --python-version 3.12` bốn package source: PASS, **219 files**.
- Hash gold300, Tree v1.1, Graph v5, Mapping v5 khớp trước thay đổi.

Không thay dependencies để xử lý warning. Lệnh mypy không chỉ định 3.12 đã
gặp syntax trong NumPy stub; chạy lại đúng lệnh verification đã ghi trong plan
với `--python-version 3.12` thì đạt, không giảm strictness/type checks.

## Live controls: technical receipt

Freeze câu/tiêu chí trước output:
[controls](../evaluation/shared-answer-contract-v3-controls.json).
Chỉ truyền question/context vào public runtime; reference/review criteria không
đi vào planner/generator. Đây là bốn Adaptive CLI controls, **không** phải phép
so sánh bốn phương pháp hay browser/SSE acceptance cho profile mới.

| Control | Final type | Calls | Tokens | Workflow time | Technical issues |
|---|---|---:|---:|---:|---|
| Thiếu dữ kiện cảnh báo học vụ | CLARIFICATION | 4 | 19.698 | 13,09 s | Không |
| Chương trình thứ hai 2014/2022 | ANSWER | 6 | 62.398 | 33,39 s | Không |
| Tra cứu học cải thiện không nêu năm | ANSWER | 5 | 60.018 | 30,07 s | Không |
| Đã nêu thiếu chuẩn ngoại ngữ | ANSWER | 6 | 51.460 | 27,20 s | Không |

**21/128 calls**, 21 START/21 FINISH, 193.574 tokens, 0 transport/output-attempt
errors, 0 judge calls; no whole-case retry. Tổng LLM transport time 99,815 s,
không tính là wall-clock startup. Runtime/input freeze vẫn nguyên sau run.
Role budgets decision/planner 1.024, fast 8.192, deep 16.384; timeout 240 s.
Tất cả actual routes là HIERARCHICAL_RAG; không suy từ đó rằng Hybrid bị mất
hoặc router đúng/sai trên toàn tập. Offline có kiểm cả hai nhánh.

## Rà nghĩa riêng với gate kỹ thuật

Đây là AI rà raw answer/context và các node canonical được ánh xạ, không phải
judge score, không phải con người chứng nhận pháp lý và không rà lại gold300.

1. **Thiếu dữ kiện — sửa được failure trước, nhưng clarification còn chưa đầy đủ.**
   Initial model vẫn hỏi PROGRAM với ví dụ ngành học. Grounded step sửa sang
   PERIOD theo nguồn và giữ CLARIFICATION, không xóa pending. Câu hỏi hiện chỉ
   hỏi năm/học kỳ; chưa hỏi khóa/quy chế và tiêu chí đơn vị. Cần cải thiện việc
   xác định toàn bộ dữ kiện thiết yếu, không gọi một slot hợp lệ là đủ hồ sơ.
2. **Chương trình thứ hai — FAIL nghĩa đã xác nhận.** Đáp án nói thời gian tối
   đa của chương trình thứ hai ở cả hai bản. E6 (2014 Điều 24(6), PDF page25)
   trong chính generator context quy định thời gian tối đa của chương trình
   thứ nhất. E25 lại dẫn Điều 16(1)(c) về văn bằng thứ hai, không chứng minh việc
   thay chủ thể/mốc thời gian của học đồng thời hai chương trình. Verifier vẫn
   PASS. Có nguồn nhưng áp dụng/diễn đạt sai; không phải retrieval miss ở ý này.
3. **Học cải thiện — nội dung control đạt khi đối chiếu nguồn.** Nêu 2010 D trở
   lên; 2014/2022 D hoặc D+, có năm và citations. Không hỏi hồ sơ không liên quan.
4. **Thiếu ngoại ngữ — kết luận hiện tại đúng, phần thêm FAIL phạm vi.** Không
   công nhận tốt nghiệp hiện tại là đúng điều kiện đã nêu. Nhưng model tự thêm
   quyền quay lại trong 3 năm tính từ ngày ngừng học, không đặt điều kiện đã hết
   thời gian tối đa. E2 (2022 Điều 47(10), PDF page50) chỉ quy định trường hợp
   đã hết thời gian tối đa; caller không nêu dữ kiện đó. Verifier vẫn PASS.

Vì vậy không báo “4/4 đúng pháp lý” hoặc gộp technical PASS thành accuracy.
Source-bound release/status guards chỉ chứng minh cấu trúc/provenance; không
giải quyết mọi entailment, applicability hoặc đầy đủ dữ kiện của Qwen4B.

## Replay lỗi holistic v5 đã lưu

Rà độc lập xác nhận Adaptive pilot-146 call46 là JSON hợp lệ; `evidenceAudit`
có 39 phần tử nhưng chỉ 6 E-ID duy nhất và nhiều E2 lặp, không đúng E1..E39.
`valid_shape` từ chối alignment; correction call47 đúng E1..E39 và final PASS.
Đây không phải HTTP failure/JSON syntax/context-limit. Lỗi attempt đầu vẫn
thuộc mẫu số technical gate v5; không nới alignment hoặc thêm attempts.

## Hồ sơ bất biến và bước tiếp

Artifacts ignored dưới `tmp/t117/`:

| Artifact | SHA-256 |
|---|---|
| `shared-contract-v3-controls-freeze.json` | `deb0391b68939e9b9cb937e3879b49587ad44331d253d89f8b2f4f6a29bf0c06` |
| `shared-contract-v3-controls-live-20261013/manifest.json` | `876591d4a98b933bbf43307d5ef127e214b929bf85aceeb44865412973a3d633` |
| `report.json` | `89d23262cfc7331bc5634dd5db2d5eb60ef95c56199716ad1d28e5e506c3cce4` |
| `cases.jsonl` | `44bd7b539587017bda713a4d74430513edcb09d2c69c5442dd8aaa794bb716ef` |
| `attempts.jsonl` | `cdf8e36ea5d8816878945767f60b8d47492f9b367c5b499bb5a82ced4d71759c` |

Reservation theo freeze ngăn reset bằng output directory khác. Không sửa file
report/raw khi rà nghĩa; ghi disposition riêng ở đây. V5/R1 history giữ nguyên.

Bước có cơ sở tiếp theo là **chuẩn bị T118 packaging/use-of-evidence**: giữ
context cố định, kiểm chủ thể điều kiện/mốc thời gian và trường hợp ngoại lệ
trong đáp án, đồng thời clarification completeness. Áp dụng shared generator
fix cho cả baseline; thiết kế một hypothesis bounded trước code/live mới.
Không mặc định sửa graph hoặc router, không mở lại R1/T116 V3. Cần profile/freeze
mới và đủ parity/web/source controls trước T117C/D; chưa tự mở development200.
