# T130B/T131C — biên bản lựa chọn và phản biện contract

15/10/2026. **COMPLETE_DESIGN_REVIEW / PENDING_IMPLEMENTATION_APPROVAL.**
Primary tự phản biện thiết kế sau khi đọc consumers và các kết quả âm trước.
Không dùng subagent/model khác hoặc gọi API; không gọi đây là independent review.
Contract: [ANSWER_LED_V1](../specs/t130b-answer-led-common-workflow-v1.md),
[ADR0093 PROPOSED](../decisions/0093-answer-led-common-workflow-proposal.md).

## Quyết định T131C

| Lựa chọn | Bằng chứng thuận/nghịch | Quyết định |
|---|---|---|
|Sửa ranking trước|Có17MRRlosses ở text→Skyline/merge, nhưng không mất annotated context coverage45cases;20workflow vẫn không tới draft|Giữ làm hướng sau, không sửa đồng thời|
|Chỉ bỏ release gate|Có thể mở đường tới draft, nhưng15abstentions và falsePASS vẫn còn; false clarification thành false answer là rủi ro|Không chọn cơ chế không có decision review|
|Thêm prompt/checklist/catalog vào flow cũ|T109/T113E/T121B/T116 có implementation và qualityFAIL; references đã chứa omissions judge vẫn bỏ sót|Không gọi đây là hypothesis mới|
|Answer-led common workflow|Đổi handoff trước draft và xét status/claim/completeness theo ý hỏi, không thêm planner; trực tiếp chạm failure modes đã có nguồn|Chọn để trình duyệt; chưa có quality evidence|

Can thiệp được chọn là một bundled profile. Các thành phần outcome schema,
vị trí gate và combined review thay cùng nhau; phép thử đầu chỉ ước lượng tác
động toàn profile, không hứa quy nhân quả từng thay đổi. Shared gain cũng không
chứng minh Adaptive thắng baseline; T132C N/H/T/A giữ dependency riêng.

## Kiểm tra local trên code thực tế

Đã gọi Pydantic validators hiện hành, không inference:

| Probe | Kết quả hiện tại | Hệ quả thiết kế |
|---|---|---|
|CLARIFICATION/missingSlots=[]|REJECTED/too_short|Không thể giả public API không đổi khi cần fact ngoài6slots|
|CLARIFICATION/missingSlots=[GPA]|REJECTED/enum|Không dùng GPA làm enum mới ngầm hoặc ép PROGRAM|
|GroundedSection/status=NEEDS_FACTS|REJECTED/enum|Cần private envelope/tagged audit mới, không parse bằng legacy rồi bỏ fields|
|load_bookrag_config|T128 full-reviewed/context36000|Giữ pinned data/context cho candidate|

Đọc `apps/web/lib/client.ts` xác nhận nó cũng từ chối missingSlots rỗng;
`query_api/app.py` SSE clarification event hiện chỉ gửi question/missingSlots.
CommonWorkflowSuite tạo native workflows riêng bằng shared owner: phải propagate
profile mới vào từng workflow, không chỉ sửa instance Adaptive. Current generator
đã dùng source references; tận dụng owner đó thay tạo quote-copy contract mới.

## Phản biện và xử lý trong thiết kế

1. **“Đây có phải bỏ safety để tăng ANSWER?”** Literal release proof không còn
   trong ON, nên không claim equivalent. Mọi status đều qua combined review;
   unsupported-claim probes và source audit là điều kiện mở full workflow controls.
2. **Draft có thể dẫn dắt reviewer:** Prompt bắt kiểm chính claim, giữ original
   text, issue và per-claim flags; negative probes cố tình có citation đúng nhưng
   kết luận sai. Vẫn có rủi ro, chỉ kết quả live mới kiểm được.
3. **Mất uncited exceptions khi bỏ evidenceAudit:** Reviewer vẫn nhận toàn
   selected context; yêu cầu kiểm status/completeness và counterexamples. Đây là
   gate thay, không chứng minh thông qua source-reference integrity.
4. **Tạo thêm bool sẽ lại tự PASS:** Server kiểm counts/consistency, nhưng không
   dùng bool làm legal proof. Không deploy nếu source controls phát hiện falsePASS.
5. **Hỏi GPA bằng PROGRAM hoặc nói corpus thiếu:** Public additive missingFacts
   và private NEEDS_FACTS/NO_SOURCE tách đúng nghĩa; REST/SSE/web cùng migration.
6. **Rule-only answer né clarification:** Nếu tất cả NEEDS_FACTS, terminal vẫn
   CLARIFICATION dù draft có rule claims; không dùng ANSWER count làm thành công.
7. **Nhiều ý, một ý thiếu dữ kiện:** Private sections giữ từng ý; chỉ ANSWER khi
   có ít nhất một ý thực sự answered/conditional verified. Các ý chưa giải quyết
   hiển thị giới hạn, không giả fully complete. Scorer chính thức giữ nguyên.
8. **Sai arithmetic dù source đầy đủ:** Giữ exact evaluator và checks hiện có;
   không thêm math model hoặc tăng tolerance. Format tách calculation và conclusion.
9. **Không công bằng với baseline:** Cùng profile, role caps, context và semantic
   review; native/internal/family giữ units riêng. Fixed-context formats là controls,
   không phải một thí nghiệm retrieval hoặc final comparison.
10. **Legacy cũng falsePASS thì có mở B không?** A chỉ kiểm safety của candidate,
    không rerun LEGACY hoặc lấy legacy failure làm điều kiện mở B. Trong B,
    legacy failures vẫn lưu đủ, không dùng chúng để dừng trước khi quan sát
    candidate. Infrastructure/drift/cap dừng toàn batch như protocol.
11. **Hai formats tạo n giả:** Gate tính48frames nhưng pairs/formats phụ thuộc;
    source gains phải trải≥2families, không dùng48 làm independent sample size.
12. **Dừng xong rồi sửa tiếp từng câu:** Một cycle A→B; FAIL/INCOMPLETE giữOFF và
    không resume/sweep trong envelope. T130C technical slices là checkpoint nội bộ.

## Envelope được làm cụ thể để review

A24candidate reviews×2attempts≤48Qwen calls; nếu đủ gate mới B96workflows×32
≤3072calls; tổng≤3120Qwen,0DeepSeek judge,8h/stage. Đây là ceiling chống loop,
không phải dự báo số calls. Chưa tạo labels/freeze/reservation hoặc dùng budget.
24workflow questions và12bad-draft probes được rà/freeze trước live,≥8families;
không sửa gold300. B gate0unsupported/0candidateERROR/no regressions/gain≥4/48
frames trải≥2families là development tolerance đề xuất cần duyệt trước triển khai.

Đợt này hoàn tất T130B/T131C ở phạm vi **thiết kế và lựa chọn**. T130C chưa làm;
T132Bqualification/T132Ccontribution/finalquality chưa đạt. Không có gain mới,
API cost hoặc model output mới để báo. Quyền user cho API thật đã ghi nhận;
chưa dùng vì việc chốt contract không cần model call và controls chưa freeze.

Verification của đợt thiết kế:3current-schema compatibility probes đã chạy và
cho các REJECTED đúng giới hạn code hiện hành; commands npm đã đối chiếu scripts
thực tế. UTF8/whitespace/fences/local links và envelope arithmetic PASS;
23protected +24historical artifact hashes nguyên, rank/selection owners nguyên.
Receipt: `tmp/t130b/design-verification-20261015.json`. Không chạy lại root tests
cho thay đổi tài liệu, không lấy2.946tests của đợt trước làm implementationPASS mới.
