# 14/10 — Đưa công việc trở lại mục tiêu Adaptive vượt baseline

**COMPLETE_OFFLINE_OBJECTIVE_REVIEW; không implementation hoặc live mới.** User
yêu cầu làm có hệ thống, không tiếp tục vá từng lỗi xa mục tiêu nghiên cứu.
Giữ kiến trúc Hybrid + Hierarchy + LLM router theo ADR0086. Hoãn đề xuất T113F
chưa được duyệt; không xóa thiết kế hoặc diễn giải việc hoãn thành quality PASS.

## 1. Kết quả đã kiểm lại, không phải một lần chạy model mới

Đọc 200 workflow records và 360 judge-stage records T121A; kiểm hai settled
seals (6 generation artifacts + 3 judge artifacts). Gọi lại
`summarize_branch_results` và so mọi trường trả về với summary đã khóa: khớp.
Chấm `rawMetricContext` bằng chính `evidence_requirement_groups`,
`FinalContextUnit.model_validate` và `score_retrieval_case(evaluate_precision=False)`.
Không đổi scorer, context, thứ tự, nhãn hay mẫu số; gold chỉ dùng chấm offline.

| Trên cùng 45 câu grounded | Native Hybrid | Hybrid nội bộ | Hierarchy | Adaptive |
|---|---:|---:|---:|---:|
| Raw selected context đủ mọi nhóm evidence của benchmark | 43 | 43 | 45 | 45 |
| Raw top5 đủ mọi nhóm evidence | 38 | 38 | 38 | 38 |
| Raw mean group Recall@5, chẩn đoán phụ | 90,37% | 89,63% | 87,78% | 87,78% |
| Có bản nháp PRE | 27 | 26 | 27 | 27 |
| Raw đủ nhóm nhưng không có bản nháp PRE | 17 | 19 | 18 | 18 |
| Primary metricContext rỗng | 18 | 18 | 18 | 18 |
| Strict PRE do judge tự động | 24 | 23 | 23 | 24 |
| Strict POST do judge tự động | 20 | 21 | 14 | 19 |

Primary Recall@5 đã công bố vẫn là **54,07/51,85/52,22/52,22%**; đây là context
được harness ghi sau workflow/gates, không tự thay bằng raw diagnostic thuận
lợi hơn. Raw đủ nhóm evidence không chứng minh đủ mọi tiền đề pháp lý, rằng gate
đã chặn sai, hoặc rằng model có thể suy luận đúng. Không cộng các hàng chồng lấp.
18 context rỗng không đồng nghĩa 18 retriever miss hay 18 lỗi cùng nguyên nhân.

Trong Adaptive, 26/45 câu raw đủ nhóm nhưng không đạt Strict POST. Trong đó
18 không có PRE; đây là tập ưu tiên phân tích đường trả lời chung, **không phải
quyền bỏ clarification/source checks hoặc phát hành các draft bị chặn**.
T121A đã định danh 52/53 workflow errors toàn 200 slots ở clarification_grounding.
T113E đã thử sửa chung, nhưng dừng vì critical false PASS; không tiếp tục nó.

## 2. Lợi ích hai nhánh và giới hạn của việc chỉ sửa router

So sánh raw Recall@5 H/T trên đủ 45 câu: H cao hơn 5, T cao hơn 4, hòa 36.
Post-hoc chọn điểm cao hơn từng câu có mean **94,44%**, so với H89,63% và T87,78%.
Đây chỉ là oracle trên **hai output đã lưu**, không phải router có thể đạt,
không là upper bound của mọi retriever hoặc bằng chứng tăng điểm có ý nghĩa.

T hơn H ở độ phủ toàn raw context tại hai câu `pilot-027`, `pilot-060`; 43 câu
còn lại hòa. Top5 T hơn H tại `pilot-027`, `pilot-029`, `pilot-060`, `pilot-073`;
H hơn T tại `pilot-012`, `pilot-142`, `pilot-146`, `pilot-158`, `pilot-215`.
Các ID này là chẩn đoán offline, **không được dùng làm routing/selection rules**.

Ở Strict POST, H/T có 14 câu cùng đạt, 7 chỉ H đạt, **0 chỉ T đạt**, 24 cùng
không đạt. Oracle H/T là21/45, so với Adaptive19/45. Không gán chênh lệch hai câu
thành lỗi router nhân quả vì các workflow sinh và kiểm output độc lập.

Suy luận có cơ sở: hai nhánh có tính bổ sung ở retrieval, nhưng lợi ích đó chưa
chuyển thành đáp án tốt hơn. Chỉ tối ưu router hiện tại không giải quyết phần lớn
thất bại chung. Cũng chưa đủ cơ sở kết luận Hierarchy vô dụng trên toàn miền.
Các adjusted CI T121A chứa/chạm0, judge provisional, mẫu là DEVELOPMENT_REUSED.

## 3. Vì sao hoãn T113F và không lặp các hướng cũ

T113F đưa thêm dữ liệu luật formalize/evaluator/renderer cho hai nhóm nghiệp vụ.
Nó có thể hữu ích cho decision support hẹp, nhưng không đổi retrieval và nếu áp
dụng công bằng thì baseline cũng hưởng phần sửa chung. Chưa có đường bằng chứng
cho thấy khoản đầu tư này giúp mục tiêu **retrieval và judge** của Adaptive.
Không chọn nó làm critical path, không tạo rule data/code/harness/live tiếp.

Không thử lại bằng tên mới các cơ chế đã thất bại:

- [T100](facet-evidence-selection-20261007.md): rank/facet coverage làm @5 giảm;
  thứ hạng subquery không phải semantic support.
- [T101](requirement-support-20261007.md): planner/support có lỗi operational,
  quote đúng không bảo đảm requirement/support đúng.
- [T113E](t113e-question-bound-20261014.md): prompt/catalog chung không ngăn
  rule sai được verifier cho qua; giữ OFF và mọi NOT_RUN/stop cũ.

## 4. Một vòng cải tiến có điểm kết thúc, không thêm nhánh công việc vô hạn

Tiếp tục trong **T121B**, không mở thêm chuỗi task F/G/H từ từng câu sai.
Mục tiêu bàn giao là một cấu hình có so sánh paired đầu-cuối và quyết định
giữ/bỏ, không phải nhiều test hoặc một bộ luật xử lý vài ví dụ.

1. **B0 — kiểm bằng chứng và chỉnh ưu tiên: đã xong ở hồ sơ này.** Không rà lại
   300 câu gold user-approved, không gọi model để đo lại điều đã có dữ liệu.
2. **B1 — chọn tối đa một can thiệp tổng quát, chưa implementation.** Ưu tiên
   khả năng chuyển evidence đã tìm được thành câu trả lời trên Qwen4B; phân biệt
   phần common answer contract với lợi ích riêng từ evidence của Hierarchy/router.
   Chốt một thiết kế đầu-cuối và một đối chứng, không sửa lần lượt từng prompt
   đến khi các ví dụ cũ đạt. Phải giải thích vì sao khác T100/T101/T113E và không
   phụ thuộc gold IDs, đáp án hoặc annotation luật theo hai chủ đề.
3. **B2 — một prototype opt-in sau khi contract được duyệt.** Shared changes
   áp dụng cả native/common Hybrid, internal Hybrid, Hierarchy và Adaptive.
   Các kiểm thử nhỏ là checkpoint nội bộ; không tự mở scope khi gặp lỗi.
4. **B3 — đo cùng điều kiện rồi đóng vòng.** Freeze mới, cùng Qwen/provider,
   model settings, budget, corpus/gold/scorer và judge profile; actual router
   cho Adaptive. Đo đủ cùng tập câu, PRE/POST/errors, raw và primary retrieval
   tách riêng; hiệu ứng common pipeline và hiệu ứng chọn nhánh không nhập nhằng.
   Không chỉ chạy lại các câu đang thua hoặc so với baseline code cũ.

**Điều kiện để B1 được chọn:** có nguyên nhân và call sites xác minh; dự đoán
được kết quả quan sát ở cả retrieval/answer stages; có test phản chứng và rủi ro
an toàn; nêu rõ phần nào không thể cải thiện retrieval trực tiếp. Một sửa chung
có thể cần thiết nhưng không tự là đóng góp riêng của Adaptive. Nếu không có
can thiệp đáp ứng, kết luận chưa có hướng đủ căn cứ và bàn luận phạm vi; không
viết runtime mới để tạo cảm giác tiến độ.

**Timebox đề xuất, chưa phải quyền live:** một ngày làm việc cho B1; sau approval
tối đa hai ngày cho prototype/verification, rồi đo/đóng vòng theo protocol mới.
Nếu quá hạn do dependency an toàn, ghi blocker và quyết định lại; không tự nối
thêm tuần sửa chữa. Không có numeric cap hoặc quality tolerance mới được duyệt
ở hồ sơ này; các gate cũ vẫn giữ. Không dùng cap dư T113E/T121A.

**Quyết định sau phép đo:** lợi ích common-only thì ghi đúng common improvement;
retrieval-only thì không claim answer win; CI chứa0 thì chưa chứng minh thắng.
Không đạt thì bỏ prototype/giữ stable, hoặc đề xuất cải tổ có bằng chứng để user
quyết định; không tự mở thử nghiệm tiếp theo. Khi chọn được cấu hình mới chuyển
T121B/C3 → T122/T123/T124. T116 quality chưa đạt thì judge tiếp tục provisional,
không dùng một kết quả diagnostic để đóng final-quality gate.

## 5. Xác minh và ranh giới lần làm việc này

Không đọc `.env`, không provider/model calls, không đổi source code/defaults.
10 protected hashes từ receipt T113D (gồm gold/index/citationTree/nguồn PDF và
artifact T117) khớp. Đã kiểm T113E closure16artifacts + finalreport và toàn bộ
317 frozen input hashes: khớp. 8tài liệu được cập nhật/kiểm links hiện hành;
`git diff --check` trên các paths này PASS. Không chạy lại root suite vì không
đổi runtime/test/config; số2713PASS là receipt lịch sử khi đóng T113E, không
phải kết quả test mới của lần rà này. Chỉ cập nhật
tài liệu hiện hành và disposition của đề xuất chưa triển khai; không sửa các
freeze, raw outputs, labels hoặc summary cũ. Không stage/commit/push/cleanup.

Input hashes để kiểm lại:

- T121A `cases.jsonl`: `4a30dfb4a437b042ebe1bffbf7de9974f08747561efcfe6ff52ac794f20cff3e`.
- T121A judge `results.jsonl`: `f14c3cf604165867891dee500fca13c2dd3b65fd2b14536ebff6e98b6fb3541d`.
- T121A summary: `162d7c1abcd9976a4f3f69efc8b3f3db276a7c208f89c4448608d8dd4d96885d`.
- Scorer: `d514c5753073b41b8ef1aa21d51337bf69b118c6b6a3e6ac57df80676b29df0d`.
- Summary implementation: `459ab1e96ac13daa6a7ccbcd526150c9de84fdad39c0c472683b67c61887626d`.

Tái lập bảng phụ: đọc sample đã freeze và `cases.jsonl`, giữ đủ45grounded cho
mỗi method; với từng row dùng `rawMetricContext` đưa vào scorer trên, đếm
`final_context_recall == 1`, `recall_at_5 == 1`, `preVerifier.draft is not None`,
và `metricContext` rỗng. Strict lấy đúng `judge/results.jsonl` theo case/method/
stage, không suy từ trạng thái verifier. Oracle retrieval là mean `max(H,T)`
theo từng case của metric tương ứng; không đổi ranking hoặc tạo context mới.
Các con số mới chỉ là cross-tab mô tả từ inputs đã khóa, không phép đo causal.

Skill planning dùng để gắn việc vào acceptance/dependencies đang có, không tạo
thêm feature. Skill documentation dùng để thay đúng mục hiện hành và đánh dấu
đề xuất T113F hoãn, giữ lịch sử. Không có bảo đảm nghiên cứu sẽ thắng baseline;
chỉ khẳng định các số đo và giới hạn đã kiểm ở trên.

## 6. T121B1 — kiểm nguyên nhân và phản biện sau khi user duyệt tiếp vòng

Đã replay **public `ClarificationAgent.resolve`**, không chỉ kiểm quote:84slots,
142calls, exact messages khớp142/142,32resolved/52error đúng outcome cũ, không
mismatch hoặc network. Phân loại first-failure riêng:24SOURCE_QUOTE,
38SOURCE_CANONICAL_QUOTE,3SOURCE_NODE,13schema,15callerfact,1JSON/truncation,
48qua model/source nhưng chưa kiểm hết callback trong phép phân loại riêng đó.
Hai phép replay không được nhập nhằng32complete-resolved với48source-valid.
39/52error slots có source failure ở ít nhất một attempt; không phải39câu cứu được.

Một hypothesis được đưa vào review: **catalog + source-reference wire** tại
clarification, server materialize căn cứ rồi kiểm bằng guards hiện hành. Không
đổi retriever hoặc luật kết luận; common improvement không là Adaptive contribution.
Hai vòng independent review và tự phản biện theo yêu cầu user đã loại bản sơ bộ:

- Intrinsic-only/quote≤2000 catalog chỉ chứa31/52anchor hợp lệ đã lưu;21anchor
  thuộc aggregate frame hợp lệ bị bỏ. Không dùng bản này.
- Full GUARD_FRAME spans theo resolver/guards cũ chứa52/52anchor đã lưu, nhưng
  đây chỉ là feasibility.84contexts/10.759spans,160span>2000ký tự,
  3.870.012bytes quote cộng dồn: phải công khai input tăng và contract-size change.
- Reviewer tái hiện canonical `A B C X A B D`, fragments `A B C`/`X`/`A B D`,
  shown `A B D X A B C`: oldguard cho quote `A B D`, greedy catalog chỉ có
  `A B C`. Vì vậy không ship nguyên SequenceMatcher hoặc gọi52/52là universal parity.
- Callback phải trả đúng materialized object đã kiểm trong≤2attempts; không
  trả wire object, không compile lại sau vòng retry. Private diagnostic/audit
  hiện có quote cap cũ, cần roundtrip/version test trước live.
- Full source quote không chứng minh reason/missing-slot/release đúng. Profile
  mới chỉ được giữ nếu qua quality controls và đo paired, không theo số schemaPASS.

Receipt chi tiết: `tmp/t121b/source-reference-feasibility-20261014.json`.
68focusedtestsPASS; T121A9artifact seals/10protectedhashes/T113E317inputsPASS.
Không sửa runtime, không provider calls, không tạo compiler hoặc control data.
Concrete contract/new envelope còn cần user duyệt theo spec-driven gate; chỉ
một hypothesis này được đề xuất, không mở thêm task F/G theo từng finding.
