# T118A — thử sources-first với context cố định

Ngày 13/10/2026; user duyệt đúng một hypothesis, tối đa80 Qwen calls, thinking
OFF/no judge/default OFF. [ADR-0084](../decisions/0084-sources-first-presentation-fixed-context.md),
[spec](../specs/t118-sources-first-presentation-v1.md).

## Disposition

**Thử nghiệm hoàn tất; FAIL_TO_PROMOTE, giữ mặc định OFF.** Đọc nguồn trước sửa
được hai reproduction generation, nhưng gây regression trộn phiên bản ở câu
tra cứu và chưa giải quyết clarification/verifier. Không bật web, không mở
development200, không chạy thêm/sweep hoặc lựa chọn presentation riêng theo đáp án.
T118A code/measurement xong; T118 tổng và T109/T116 quality vẫn mở.

## Thiết kế và verification

Chỉ đổi top-level key order của user payload: citedSources/evidence đứng trước
question/context/pending/draft. Một helper dùng chung grounding, generation đầu/
repair và local/holistic verifier; Python opt-in qua runtime/common methods.
System prompt, output schema, source excerpts, E-ID/order, facts, model, decoding
và role budgets không thay. Không kích hoạt R1, fine-tune, ACD hoặc retrieval mới.

8 inputs gồm6generation +2clarification; mỗi input có LEGACY_ORDER và SOURCES_FIRST,
first-profile order cân bằng4/4. Bốn saved reproductions/controls đã dùng phát
triển và bốn contrast được khóa trước outputs; không gọi tập này là held-out
hoặc độc lập về family. Obligations là AI source review, không human certification.
Nguồn contrast đối chiếu canonical nodes 2014 Điều24(6)/16(1)(đ)/38/41 và 2022
Điều47(10); không rà hoặc chỉnh lại gold300.

- Helper/role/wiring/budget/packet tests RED → GREEN. Mock chạy đủ16 slots và
  kiểm HTTP401 dừng, giữ15 NOT_RUN; không mạng trong unit tests.
- Mutation đảo priority evidence/citedSources bị1test bắt; restore helper hash
  `cea31c696fffc5a13da060d2c993f80d935e753e23c1cd296e183574dafa7229`.
- Root **2.220 PASS**, 1 existing Starlette/httpx warning, 139,37s.
- Ruff `packages apps/api` PASS; mypy Python3.12 bốn source packages PASS,
  **221 files**. 24 focused tests cuối đạt trước mutation/full regression.
- Prelive: đủ8inputs/16pairs, sum of stage caps80. Full context mỗi profile giữ
  nguyên units/text/ordering. Gold/Tree/Graph/Mapping hashes khớp trước run.

Freeze kỹ thuật ban đầu gặp missing parent directory trước bất kỳ provider
call/reservation nào. Đã sửa package preparation và thêm test tạo parent/exclusive
freeze; không phải lỗi API, không chạy lại live slot hoặc reset counter.

## Kết quả kỹ thuật và chi phí

**38/80 physical calls**, 38 START/38 FINISH, 16rows:14COMPLETE/2ERROR/0NOT_RUN.
0HTTP/transport errors nhưng **4 output-attempt errors**, hai ở mỗi profile;
technical gate **FAIL**, kể cả lỗi schema được transport200 trả về. Judge0.
Không unexpected failure hoặc input drift; freeze vẫn khớp sau run.

| Profile | Calls | Tokens | Tổng LLM transport time |
|---|---:|---:|---:|
| LEGACY_ORDER | 19 | 205.826 | 98,609s |
| SOURCES_FIRST | 19 | 218.635 | 101,829s |

Source-first không giảm token trong lượt này; dùng thêm12.809tokens (~6,22%).
Đây không phải giá tiền invoice hoặc kết luận latency ổn định. Không có model
reasoning tokens, không router/planner/retrieval/repair semantic/full web workflow.
Hai attempts sửa cấu trúc hiện có vẫn được tính, không whole-case retry.

Audit actual request: **8/8 initial generation/clarification pairs** có cùng
parsed user data, system message và effective schema; chỉ key order khác.
Verifier nhận draft/citations/claim count do từng profile sinh nên các payload/
effective schemas ở bước ấy có thể khác: không gọi đây là fixed-draft verifier
ablation hoặc quy mọi thay đổi verdict riêng cho thứ tự key của verifier.

## Rà nội dung riêng, không dùng verifier làm nhãn

AI đối chiếu câu hỏi, frozen obligations, source context và citations; không gọi
đây là judge score/Strict3-axis hoặc accuracy pháp lý đã có human review.

| Control | LEGACY_ORDER | SOURCES_FIRST |
|---|---|---|
| Chương trình thứ hai 2014/2022 | Sai chủ thể thời hạn; verifier PASS | Giữ chủ thể 2014 và mốc2022; verifier PASS |
| Thiếu ngoại ngữ, chưa nêu hết thời gian tối đa | Tự thêm quyền3năm; verifier PASS | Kết luận đúng phạm vi; verifier FAIL |
| Học cải thiện không nêu năm | Đúng ba bản | Gộp thành D trở lên, sai phạm vi2014/2022; verifier PASS |
| GPA thiếu dữ kiện | Hỏi PERIOD, chưa đủ cohort/unit policy | ERROR, release không hợp nguồn/caller |
| Đã vượt thời gian tối đa chương trình thứ nhất | Kết luận đúng; verifier FAIL | Kết luận đúng nhưng ngắn; verifier FAIL |
| Đã hết tối đa, ngoại ngữ đạt sau2năm | Quyền đề nghị đúng, giải thích ngắn | Quyền đề nghị đúng, giải thích ngắn |
| 8,4 theo2014 | B+ đúng | B+ đúng, ngắn |
| Cohort/year/criterion đã nêu đủ | ERROR, hỏi lại slot đã biết | Ready đúng, không hỏi lại |

Ở riêng6generation inputs, có hai sửa lỗi và một regression mới ở draft; không
suy từ điểm đếm nhỏ này rằng profile tốt hơn. Cả hai profiles còn semantic errors,
clarification errors và verifier false rejects. Positive control bị regression
và zero-error gate không đạt, nên không promote dù có hai ví dụ được sửa.

### Các nguyên nhân đã xác nhận

1. **Trộn phạm vi giữa văn bản:** source-first draft học cải thiện viết chung
   D trở lên thay vì nêu riêng D/D+ của2014/2022. Có citation/coverage không chứng
   minh cùng một claim đúng với mọi văn bản được dẫn.
2. **False reject do hiểu coverage:** ở contrast vượt thời gian, E1 Điều24(6)
   đã chứng minh kết luận; E2 Điều16(1)(đ) nhắc lại ràng buộc thời gian, không
   thêm tiền đề độc lập. Holistic vẫn đòi nguồn liên quan phải được dẫn/phản ánh.
   Legacy còn báo E1 uncovered dù claim dẫn E1. Không nới guard để lấy PASS.
3. **Phạm vi câu hỏi/điều kiện ngoại lệ:** nguồn quyền quay lại3năm chỉ áp dụng
   khi đã hết tối đa. Caller negative chỉ hỏi thiếu ngoại ngữ hiện tại; không
   được ép thêm một quyền chưa đủ dữ kiện vì nguồn liên quan cùng chủ đề.
4. **Clarification output integrity:** sources-first saved GPA attempt1 dùng
   quote rút gọn có dấu `...` và lấy quy định làm inputQuote; attempt2 gán E6
   cho node không thuộc E6. Guard từ chối cả hai; rationale còn so ngưỡng sai.
5. **Known fact propagation:** legacy contrast đầu tiên đánh dấu PERIOD thiếu
   dù context đã cung cấp năm thứhai. Correction sau vi phạm release/conditional
   shape; inputQuote lại lấy từ quy định, không caller. Source-first đối chứng
   này ready đúng. Không sửa schema hoặc thêm attempts theo kết quả.

Phân loại này dựa raw outputs đã lưu; không gọi lỗi contract là lỗi transport,
không sửa dataset, không suy tất cả lỗi bắt nguồn từ graph/router/context dài.

## Artifacts và bước tiếp

Raw receipt dưới ignored `tmp/t118/sources-first-live-20261013/`; source review
ghi file riêng `source-review.json`, không sửa report/cases/journals/freeze gốc.

| Artifact | SHA-256 |
|---|---|
| `sources-first-freeze-proposed.json` | `0d05804adf11ac04651874b58001d0e46b31056ec462544f9c80b2d889f94a09` |
| `manifest.json` | `adac95cd60948ec14dbb0c4745c4604e3a327e828de2d0ded0db538d004bd537` |
| `report.json` | `c94469802b29c63581a6212c061dcd34404652fa351a52e0ba281f671cf4abd5` |
| `cases.jsonl` | `c1425ea592f9f212e456132574f9a2ecc81fa96e458773b1e338316186f2da30` |
| `attempts.jsonl` | `5557e958068d0e8c19b4486bf4d4a0540ceed6707a12b1246c29af10d6c908bc` |

Giữ profile OFF và đóng **hypothesis** này, không đổi failed gate sang PASS.
Bước kế tiếp là checkpoint C2: dùng saved drafts/source review để chốt lỗi
verifier necessity-versus-topic relevance và per-document scope, rồi duyệt
contract/phép đo tiếp nếu cần. Không mở lại R1 hoặc làm prompt sweep. Việc chuẩn
bị diagnostic protocol mới/T125B/T126A có thể làm offline, nhưng batch200 hoặc
model-based experiment khác cần đúng disposition/freeze/acceptance của task.
