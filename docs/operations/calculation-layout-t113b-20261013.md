# T113B — shared arithmetic layout guard đã sửa và kiểm offline

13/10/2026. **COMPLETE trong scope kỹ thuật đã đặt**, providerCalls0.
[Chẩn đoán T117A](saved-workflow-audit-t117a-20261013.md),
[task/acceptance](../../tasks/todo.md).

## Lỗi và thay đổi

Whole-claim equation regex cũ đọc toàn prose như unit và có thể chặn phép tính
đúng khi prose chứa số/citation, hoặc nhận unit tùy ý. Inline support gắn với
experimental rule-witness flag nên default/common methods không có cùng
presentation behavior. Same-claim conclusion không được so với equation vì
guard bỏ qua whole claim bắt đầu bằng “Phép tính”.

Parser mới đọc một equation hữu hạn sau label, tách boundary dấu chấm/chấm phẩy/
newline/citation khỏi prose. Nhận decimal và exactfraction, allowed unit tokens
%,tínchỉ,GPA,điểm/điểmthưởng,năm/tháng/ngày/giờ/phút/họckỳ. Đơn vị không nhận diện,
arithmetic tail/chained equation, second label/equation hoặc expression thực thi
bị reject. Sourcedoperands,exactFraction,rounding/tie policy và conclusion
agreement tiếp tục kiểm; conclusion trong cùng claim cũng được đối chiếu.

Shared CitationVerifier bật inline equation presentation cho tất cả profiles và
cả Hybrid/Hierarchy/native common workflows. Không thêm LLM call hoặc sửa
semantic prompt. Public utility `allow_inline=False` vẫn yêu cầu label ở đầu
claim; `True` cho phép phần dẫn nhập, cùng một bounded equation parser.
Đây là format+arithmetic checks; legal unit applicability và điều kiện nguồn
vẫn cần semantic review, không giả dimensional reasoning đã hoàn thiện.

## RED → GREEN và replay

Thêm25purelayout cases và2four-method integration cases. RED13FAIL/22PASS
trong layout+common subset; lỗi gồm citation boundary, credit conclusion,
exactfraction inline và unknown unit. Negative integration fixture ban đầu thiếu
repair responses đã được sửa để cấp đủ2repaircycles, không đổi expected outcome.

GREEN127focusedPASS sau review: calculation layout, existing arithmetic/inlinearith/verifier
và common baseline suite. Cả4methods chấp nhận đúng128−92=36kèmprose, chặn
128−92=35 và vẫn abstain sau2unchangedbadrepairs. Thay đổi số/credit totals,
fraction decimal, rounding, injection, zero division và hidden equations đều kiểm.
Review phát hiện equation ẩn ở phần dẫn nhập inline: thêm1REDFAIL, cùng boundary
guard sửa thànhGREEN. Mutation bỏ suffix second-equation check tạo1FAIL/8PASS,
restore exactSHA và35focusedPASS trước prefixfollow-up; không gọi model hoặc
sửa historical verdict.

Public arithmetic-only replay trên draft `positive-rank-and-exception` đã khóa
củaR1: `calculation_issues(... allow_inline=True) == ()`. Không replay semantic
review, không gọi API, không sửaR1FAILreport. Source/code fingerprint đã đổi nên
frozen R1 phải tiếp tục fail code-drift validation; không sửa manifest để chạy lại.

Root trước prefixreview **2145passed**,1existingStarlettewarning,113,08s.
Final root sau prefix: **2146passed**,1existingwarning,115,13s.
Ruff ba packagesPASS,mypy196sourcefilesPASS. Sau bỏ constant prefix đã không
cònconsumer, focused126PASS/RuffPASS kiểm lại. Lần root đầu chưa chạy được tmp fixture vì chọn nested
basetemp có parent chưa tồn tại: WinError3; đã dừng và dùng existingtmp parent.
Đó là lỗi setupverification, không tính là regression runtime hoặc che output.

```powershell
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/t113b-reviewed-root-20261013
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

## Fingerprints và bước kế tiếp

Arithmetic SHA `3e4a320bb39097fe55ac0e92b1ecbde342e18f839f4874e57ac5beec3bb5f5a2`;
verifier SHA `afb9b0cadceb8ea7e65ad3b2d11d482aa47ef6580b2064ff7aafc6757459d0ac`.
Files: arithmetic.py, verification.py, test_calculation_layout.py và common
baseline test. Không thayretrieval/index/encoder/gold300/env; R1 STOPPED giữ.

T109H1 technical matrix đã có; T117B1 đã chuẩn bị v5 cụ thể và offline freeze.
V5run-policy enforcement/approval còn cần trước live; code guard đã tốt hơn
không đủ chứng minh model hiểu nguồn tốt hơn hoặc Adaptive vượt baseline.

V5draft-r1freeze trước review giữ `tmp/t117/protocol-v5-proposed`, NOT_RUN và
superseded; final r2 tại `tmp/t117/protocol-v5-proposed-r2`, same50IDs và
PENDING_REVIEW. ProtocolSHA `46279c23bfaf5145191001dbe01c579697635b8dbd32c159524ebb5a620b8333`,
manifestSHA `e0bcf110b472365dcc55e86477e38f615d65fba9cc0cb88551606216656db72a`.
6newdoclinks tồn tại,5historical hashes(dataset300/v4/R1reports) vàdiffcheckPASS.
