# C2A — Replay verifier và chọn bước tiếp theo

13/10/2026. **OFFLINE_AUDIT_COMPLETE / NEXT_DISPOSITION_PENDING**.
Không gọi API, đọc `.env`, đổi prompt/runtime, sửa gold300 hoặc chạy lại T118A.

## Kết quả

Replay **12/12 generation verdicts** khớp nguyên vẹn kết quả đã lưu. Mỗi lời gọi
replay kiểm đúng toàn bộ messages và effective JSON schema trước khi cấp response
đã lưu; không chỉ tái tính từ boolean trong report. Frozen code/source inputs được
kiểm trước/sau, không có fallback live hoặc sinh đáp án mới.

Giữ **16/16 rows** của T118A: 14 COMPLETE, 2 ERROR. Hai ERROR thuộc clarification;
bốn output-attempt errors không phải bốn workflow lỗi. Tổng live lịch sử vẫn là
38 calls, không tăng trong audit này.

Đối chiếu **core conclusion/applicability** của 12 drafts theo rà AI đã lưu:

| Core review / verifier | PASS | FAIL |
|---|---:|---:|
| Kết luận chính được nguồn hỗ trợ | 6 | 3 |
| Kết luận chính sai phạm vi/điều kiện | 3 | 0 |

Đây là rà AI có chủ đích, không mù profile, trên development controls. **Không**
phải Strict accuracy, calibration, nhãn human-reviewed hoặc tỷ lệ lỗi tự nhiên.
Một số đáp án core đúng còn thiếu giải thích; ghi chú completeness trong
`source-review.json` giữ nguyên. Replay tái lập hành vi code, không xác nhận model
đã suy luận đúng pháp lý.

## Những verdict cần chú ý

| Case / profile | Calls verifier | Đối chiếu nguồn / gate |
|---|---|---|
| second-program / LEGACY_ORDER | 2, 3 | PASS sai: Điều 24(6)/2014 trong E6 nói thời gian tối đa của **chương trình thứ nhất**, đáp án đổi thành thứ hai. |
| decisive-negative / LEGACY_ORDER | 11, 12 | PASS sai: tự thêm quyền trở về trong 3 năm, dù caller chưa cho điều kiện đã hết thời gian tối đa của Điều 47(10)/2022. |
| undated-lookup / SOURCES_FIRST | 17, 18 | PASS sai: gộp D trở lên cho các phiên bản, mất giới hạn D/D+ của 2014/2022 dù có đủ citation/document coverage. |
| decisive-negative / SOURCES_FIRST | 8, 9 | FAIL trên core đúng: E2 nói thời gian trở về; E5 mức chuẩn; E8 chuyển trường. Không phải cả ba là tiền đề bắt buộc cho vế chỉ hỏi hiện chưa đạt ngoại ngữ có được tốt nghiệp không. |
| first-program-bound / LEGACY_ORDER | 23, 24 | FAIL trên core đúng: holistic báo E1,E2 chưa covered dù đã dẫn E1, là điều khoản trực tiếp đủ kết luận cho dữ kiện thời gian đã cho. |
| first-program-bound / SOURCES_FIRST | 26, 27 | FAIL trên core đúng: E2 nhắc lại giới hạn thời gian, không thêm điều kiện độc lập cần được dẫn để trả vế hỏi này. |

Tên ngắn trong bảng là phần sau `t118-saved-` hoặc `t118-contrast-`; full caseIds
và lý do ở [labels](../evaluation/c2-t118-core-verdict-labels-v1.json) và report.
Không dùng phép đếm có citation để suy ra đúng nghĩa.

**Local semantic review cho cả 12 drafts:** mọi claim `supported=true`, các checks
`complete/applicable/granular=true`. Ba rejects chỉ phát sinh tại holistic coverage.
Prompt local đã yêu cầu đúng phạm vi từng văn bản; prompt holistic đã phân biệt
quy tắc cần thiết với đoạn chỉ cùng chủ đề. Vì vậy chưa đủ căn cứ nói nguyên nhân
là thiếu một câu nhắc hoặc thêm cùng lời nhắc sẽ sửa được lỗi.

Clarification: hai profile có hai lỗi cuối cùng và một lần hỏi chưa đủ dữ kiện;
source-bound guards đã chặn release/quote/known-slot không hợp lệ. Đây là lỗi
model chọn facts, so ngưỡng hoặc tạo output contract; không được bỏ guard cho PASS.

## Tầng lỗi xác minh và điều chưa biết

- **Đã xác minh:** generation dùng sai chủ thể/điều kiện/phạm vi khi căn cứ hiện
  diện; local verifier nhận nhầm; holistic verifier đòi căn cứ không cần thiết;
  clarification output bị guard từ chối đúng trong các attempts đã rà.
- **Chưa xác minh:** tỷ lệ các lỗi này trên sample50/bốn methods, lợi ích riêng
  router, candidate/selection miss của Hybrid so với Hierarchy, chất lượng judge
  trên outputs mới. T118 không gọi retrieval/router nên không quy lỗi cho graph.
- **Không đủ bằng chứng:** sources-first sửa ổn định, thêm reranker sẽ giải quyết
  semantic errors, bỏ coverage gate sẽ nâng độ chính xác, hoặc Adaptive đã thắng.

## Disposition đề xuất

Giữ sources-first OFF, không mở lại R1 hoặc sweep prompt/verifier. C2A hoàn tất;
C2 tổng cần chốt hướng với user và vẫn thiếu comparison T117C/D.

Chuẩn bị **protocol v6 diagnostic** trên default shared contract v3, thay vì chờ
small model không mắc bất kỳ output lỗi nào rồi mới đo. Thay đổi duy nhất được
đề xuất ở gate thí nghiệm: handled role-output errors/semantic mistakes được
giữ như outcome trong mẫu số, không chặn toàn phép đo khi hạ tầng/lineage/parity
đã được kiểm. Runtime rejection, release gates, scorer, rubric và ngưỡng không đổi.
Đây là thay dependency đã duyệt ở v5, **cần approval mới**, không tự mở batch200.
[Đề xuất chi tiết](../specs/c2-diagnostic-next-step-v1.md).

## Tái lập và verification

API `edu_law_eval.saved_verdict_audit.audit_saved_verdicts` chỉ đọc các artifact
hash-bound và trả report. CLI mỏng in report ra stdout, không ghi đè hồ sơ.

```powershell
$env:UV_CACHE_DIR='D:/edu-law-chatbot/tmp/uv-cache'
$env:PYTHONIOENCODING='utf-8'
uv run --locked --offline python -m edu_law_eval.saved_verdict_audit --freeze tmp/t118/sources-first-freeze-proposed.json --source tmp/t118/sources-first-live-20261013 --labels docs/evaluation/c2-t118-core-verdict-labels-v1.json
uv run --locked --offline pytest packages/eval_harness/tests -q -p no:cacheprovider --basetemp=tmp/c2-eval-regression
uv run --locked --offline ruff check packages/eval_harness
uv run --locked --offline mypy --python-version 3.12 packages/eval_harness/src
```

RED: module chưa tồn tại → collection failure đúng. GREEN: 19 focused tests;
eval regression **519 PASS**; Ruff PASS; mypy **61 source files PASS**.
Mutation đảo schema-equality check → 2 FAIL/17 PASS; restore đúng SHA-256
`e2a206a09c8ba010ee87cf5418c7cdc8b43b2e8cafcdd72d8d000f52c4a33626`.
Full root regression **2239 PASS**, 1 warning Starlette/httpx đã có, 143,20s:
`uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/c2-root-regression`.
Không dùng số cũ 2220 thay cho verification của thay đổi này.

Raw report: `tmp/c2/t118-verdict-audit-20261013/report.json`, SHA-256
`877b3bf5884f0a20acbe301c20b5b007d7cb7162e8f2bb7ba8b6210d5253cf35`.
Labels SHA-256 `d155410077569ec042dec3208ac6b554b1f91f4ec30cbe5408e048a7ba05d3b3`.
Report ghi nguyên bốn input hashes (freeze/cases/attempts/source-review); original
frozen existing code/source files không sửa. Module audit mới không là code đã
chạy ở live T118A, không sửa manifest cũ để giả freeze mới.

Self-review: không thêm dependency, execution từ nguồn không tin cậy hoặc model
live; tests bắt missing/duplicate label/row/receipt, coerced boolean, request/schema
drift và extra/unconsumed calls. Core-only labels tách rõ khỏi full-answer scoring.
