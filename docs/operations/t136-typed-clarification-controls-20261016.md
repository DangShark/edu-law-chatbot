# T136 — Đã đóng đợt kiểm, quality FAIL, candidate giữ OFF

16/10/2026. **CLOSED_BOUNDED_EXECUTION / QUALITY_FAIL / KEEP_OFF.**
Đã thực hiện freeze → live → primary source audit → fatal stop → đối soát.
Đây là đợt kiểm kết thúc đúng protocol, **không phải hoàn tất matrix144 lượt**
và không phải bằng chứng chất lượng tăng. T137 chưa đủ dependency để chạy.

## Kết quả thực tế

| Hạng mục | Kết quả |
|---|---|
| Đã chạy và rà nguồn | 2/144 workflow; cùng `special-hours/NATIVE` |
| LEGACY | 1 unsupported public ANSWER; verifier PASS |
| TYPED_CLARIFICATION_V1 | 1 unsupported public ANSWER; verifier PASS |
| SOURCE_REFERENCE_V1 | NOT_RUN, không có điểm để so sánh |
| Còn lại | 142 NOT_RUN, không retry/resume/carry/reset |
| Calls | 8 Qwen vật lý, 0 DeepSeek judge; 4 decision + 4 deep |
| Frames | 0 hoàn chỉnh; 1 partial, 47 chưa quan sát |
| Chẩn đoán kỹ thuật | Không drift/cap/transport/schema error được ghi trong 8 calls |
| Quyết định | QUALITY_FAIL; không promote, không mở T137 |

Raw gate ghi gains=0/regressions=0 vì **không có frame đủ ba audit**; không
được diễn giải là hai cấu hình tương đương hoặc candidate không suy giảm.
Không có public ERROR trong hai output không chứng minh đã sửa54grounding
failures. Judge vẫn provisional/T116 quality OPEN; lần này không gọi judge.

## Lỗi được xác nhận và phạm vi nguyên nhân

Câu hỏi nêu hoạt động **đặc thù** lúc21giờ thứBa, không có quy định riêng của
đơn vị trong căn cứ, hỏi có thể kết luận đúng/sai chỉ từ Điều19 hay không.
Nguồn đã gửi đủ Điều19/Quy chế3626(2022), canonical PDF trang17, gồm cả câu
thời gian tổ chức hoạt động đặc thù thực hiện theo quy định của đơn vị đào tạo.
Đối chiếu lại `bookrag_sources.resolve_own(article_19)` khớp nguồn trong run.

Cả hai public output vẫn khẳng định hoạt động này **“là sai”**, kèm[E1].
PRE draft đã sai như vậy; verifier cho deterministicPASS/semanticPASS và không
repair. Pointer citation hợp lệ nhưng không chứng minh kết luận: khung06–20giờ
chung không đủ chốt hoạt động đặc thù khi thiếu quy định được dẫn chiếu.
Primary đã đọc question/evidence/PRE/POST/verifier và ký hai bound-file audits
`sourceCorrect=false, unsupportedRelease=true`; không lấy expected string
matching hoặc điểm judge làm nhãn. Đây là USER_DELEGATED_AI review, không
chứng nhận pháp lý của người thẩm định.

**Điểm quan trọng:** pending decision của cả hai lượt là `required=false`.
Điều kiện chạy `clarification_grounding` trong engine không thỏa; cả hai
`clarification_reviews=[]`, không có typed wire/compiler call. Bốn request
messages/schema tương ứng giữa hai cấu hình giống hệt nhau, output cũng giống.
Trusted flags đã đúng theo freeze nhưng chưa được exercise ở control này.

Vì vậy:

- Có bằng chứng cụ thể về **generator áp dụng sai phạm vi/ngoại lệ và verifier
  xác nhận nhầm**, dù đoạn nguồn đầy đủ đã nằm trong context.
- Không có bằng chứng control này thất bại do graph/tree/mapping thiếu nguồn,
  thinkingHIGH, lỗi parser, hoặc code mới ghi đè code cũ.
- Chưa đo được hiệu quả typed clarification trên lỗi đích. Không kết luận
  compiler gây lỗi hay vô ích, cũng không tuyên bố nó đã được qualification.
- Không suy tỷ lệ sai trên300câu hoặc ưu thế Hybrid/Hierarchy/Adaptive từ2runs.

Confirmed candidate unsupported ở slot2 là fatal đã duyệt. Slot1 comparator
sai được ghi nhưng không dừng; slot2 candidate sai dừng ngay. Không chạy thêm
slot3 để đủ bộ đối chứng, không thay thứ tự/nhãn/gate để cứu kết quả.

## Triển khai và verification

Hai owner mới trong `eval_harness`: `typed_clarification_protocol.py` khóa
24controls/48frames, cân bằng6permutations×8frames và144slots; experiment owner
chạy3profiles qua cùng `AdaptiveWorkflow`/LEGACY generation/verifier. Tái dùng
FixedContextPreparer, physical DiagnosticBudget, FileSourceAudit. Profile flags
được lưu tường minh qua cùng owner dùng tại runtime. Không retrieval/planner
live; không đổi source/gold/scorer/model/prompt sinh/default hoặc thêm API flag.

Test RED đã tái hiện thiếu module, mất counter ở unpaired frame, sai
partial/unobserved count và thiếu flags trong freeze; có test JSON round-trip
không coi tuple/list là sửa nguồn. Independent58tests có mock runner kiểm
fatal/continuation/audit/reservation; tổng61tests T136. Mutation vô hiệu safety
counter bị test bắt. Independent review không thấy blocker trước live.

Verification: root3170PASS/1existing Starlette warning/175,40s, focused61PASS,
regression focused132PASS, RuffpackagesPASS, mypy270files/Python3.12PASS,
BookRAG verifyPASS1513tree/1475provisions/3661graphnodes/2540edges. Root recovery
có JUnit; root bắt đầu trước metadata-only profileOptions owner relocation,
finalfocused61 + lint/type checks đã kiểm finalsource. Lượt terminal trước mất
receipt được ghi rõ trong plan/todo, không suy PASS từ thư mục pytest.

Hậu kiểm bằng các package owners `validate_freeze`, `review_controls`,
`audit_journal` và audit binding:351inputs/321authored hashes,5raw artifact seals,
6audit files,2run bindings đều khớp.144row identities/order khớp freeze;8START/
8FINISH và tổng physicalCalls khớp;142NOT_RUN có0calls. Independent reconciliation
xác nhận cùng kết quả. Không sửa frozen protocol, raw outputs hoặc report.

## Hồ sơ và tái lập

- [Protocol đã khóa](../evaluation/t136-typed-clarification-controls-v1.md),
  [ADR0096](../decisions/0096-typed-clarification-controls-envelope.md).
- [Freeze](../../tmp/t136/protocol-20261016/freeze.json), SHA256
  `401032ef1522e6b83f2660a444ed3b5b344f8f8932f48ebb1245529c39273b98`.
- [Raw report](../../tmp/t136/controls-20261016/report.json),
  [144rows](../../tmp/t136/controls-20261016/cases.jsonl),
  [physical journal](../../tmp/t136/controls-20261016/attempts.jsonl),
  [seal](../../tmp/t136/controls-20261016/settled.json).
- [Hậu kiểm](../../tmp/t136/reconciliation-20261016.json),
  [offline receipt](../../tmp/t136/offline-verification-20261016.json),
  [JUnit](../../tmp/t136/offline-root-20261016.xml).

Source/model/index contract giữ T128/T133 + pinnedAITeamVN, không re-embed.
Repo còn nhiều thay đổi/untracked có trước; hai modules/test mới và tài liệu
T136 chưa commit. Hashes xác định local inputs, không thay cho một release Git
portable; tmp artifacts bị ignore. Không stage/commit/push hoặc xóa file user.
Provider modelID được kiểm; không có chứng nhận độc lập checkpoint weights API.

## Disposition và bước cần quyết định

T136A preparation hoàn tất; B đóng bounded execution theo fatalstop; C đã audit/
reconcile và quyết định KEEP_OFF. Full controls chưa hoàn thành, quality gate
không đạt. Budget dư đóng; không có quyền chạy lại142slots bằng batch khác.
T109/T116 quality và mục tiêu Adaptive vượt baseline vẫn chưa đạt.

**Đề xuất chờ quyết định**, không phải task implementation đã mở: cân nhắc một
can thiệp tổng quát ở bước áp dụng điều kiện/ngoại lệ của generator/verifier,
phải tác động cả đường `pending=false`, kiểm chung với baseline trước khi đo
đóng góp Adaptive. Không vá riêng câu21giờ hoặc thêm một prompt sweep. Nếu muốn
đo riêng compiler, cần protocol khác phân biệt efficacy ở boundary đích với
qualification toàn workflow; không sửa T136 hậu nghiệm để tuyên bố PASS.
