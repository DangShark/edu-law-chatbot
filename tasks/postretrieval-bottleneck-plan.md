# T135–T137 — Một nút nghẽn chung, sau đó đo lợi ích Adaptive

Ngày 16/10/2026. **T135_COMPLETE_OFFLINE / T136_CLOSED_QUALITY_FAIL / KEEP_OFF / T137_BLOCKED.**
User chốt: xử lý một nút nghẽn có tỷ trọng lớn → kiểm độ đúng chung → đo lợi
ích riêng của Adaptive. Checklist thực thi duy nhất ở đầu [todo.md](todo.md);
[plan.md](plan.md) giữ hướng và dependency. File này chứa contract công việc,
không lấy mô tả kế hoạch làm implementation hoặc kết quả thực nghiệm.

T136 đã freeze/chạy/audit và dừng fatal slot2:2outputs/8Qwen/0judge,
142NOT_RUN. LEGACY và typed cùng bỏ điều khoản hoạt động đặc thù theo đơn vị
ở Điều19 và khẳng định21h sai, verifierPASS; không có typed grounding call.
Đã reconcile351inputs/321authored/5rawseals/6auditfiles/2bindings và replay gate,
independent check khớp. [Report](../docs/operations/t136-typed-clarification-controls-20261016.md).
B/C đóng bounded cycle QUALITY_FAIL, không fullmatrix/paired efficacy hoặc
superiority claim. GiữOFF/noresume/carry/sweep. NEXT quyết định hướng mới;
T137blocked, không tự triển khai đề xuất generator/verifier condition handling.
Các NEXT/pre-live statements dưới đây là checkpoint lịch sử trước closure này.

## 1. Bằng chứng và câu hỏi phải giải quyết

[T132C](../docs/operations/t132c-branch-contribution-20261015.md) đã chạy đủ
200 workflow N/H/T/A: 54/55 ERROR ở `clarification_grounding`, 73/180 grounded
runs không có draft. T/A đủ các nhóm căn cứ được annotation ở 45/45 câu;
Strict POST N/H/T/A =20/21/16/20 trên45 theo judge provisional, chưa superiority.
54 là số workflow lỗi, không phải54 nguyên nhân độc lập; no-draft cũng gồm
các outcome khác ERROR. Không suy coverage đủ mọi ngoại lệ pháp lý.

[T134](../docs/operations/t134-answer-led-recheck-20261015.md) đã kiểm nguyên
ANSWER_LED_V1 sau sửa audit transport: A24/24 negative rejects; B27outputs,
13completedpairs có1gain/1regression/11ties và unsupported candidate release
khi bỏ điều kiện của quy định. QUALITY_FAIL/OFF,69NOT_RUN theo fatalstop.
Điều này bác bỏ việc coi một reviewer gộp hoặc bỏ bớt bước là lời giải đã đạt.

**Câu hỏi T135:** lỗi tập trung ở clarification đến từ contract/source binding,
quyết định missing facts, khả năng model hay nhiều cơ chế khác nhau? Chỉ chọn
can thiệp khi saved evidence và replay ủng hộ cause; UNKNOWN là kết quả hợp lệ.
Hướng xem xét là tách xác định dữ kiện thiếu khỏi diễn giải/chứng minh toàn bộ
đáp án, nhưng chưa chọn thay schema/prompt trước khi hoàn tất chẩn đoán.

## 2. Phạm vi, phiên bản và quyền

- Giữ Adaptive = router + Hybrid(dense/BM25/RRF) + Hierarchy(BookRAG).
- Serving bundle: `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015`;
  citation Tree `data/processed/clean-tree-v1-1.json`, mapping trong bundle đã
  kiểm T133. Consumer lấy từ config/manifest thực tế, không chọn processed v5
  bằng tên. AITeamVN revision `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`,
  1024 dimensions/L2/no-prefix/max2048. Không đổi input thì không re-embed.
- Query-time Qwen3.5-4B EmpirioLabs; official DeepSeek judge/data-building;
  temperature0, query thinking/web OFF. Không fine-tune/ACD/Modal/model migration.
- Baseline runtime hiện hành là LEGACY, không có tuyên bố đã đạt chất lượng.
  Candidate cũ FAIL giữ OFF; rollback là cấu hình/code snapshot đã ghi hash,
  không sửa raw/seal lịch sử. Không tự bật web/default khi technical PASS.
- Hướng đã được user duyệt và yêu cầu thực hiện. T135 đã triển khai prototype
  trusted OFF và kiểm offline; chưa gọi inference hoặc đổi runtime mặc định.
  Quyền dùng model thật đã có được kế thừa; mỗi batch mới phải có
  envelope cụ thể, còn hiệu lực, khóa caps/deadline/sample/order/stop/gates trước
  output. T132C/T134 đã đóng, không resume/reset/carry/retry cả case.
- Giữ gold300 đã được user duyệt và scorer. Chuẩn bị reference của controls
  riêng không phải duyệt lại/sửa300. Không gắn gold IDs/expectedAnswer vào luật
  runtime. Nếu sửa nghĩa contract/gate, ghi ADR/spec cụ thể trước implementation;
  chỉ hỏi quyết định vượt quyền, không hỏi lại quyền live tổng quát đã cấp.

## 3. Mốc T135 — Chẩn đoán có giới hạn và một can thiệp

**Dependency:** T132C/T133/T134 đã đóng. **T135 COMPLETE; T136 đóng QUALITY_FAIL.**

Full resolve đã replay141attempts/84workflows,0hash/error mismatch;54errors
đượcaccount đủ23canonical-quote/7quote/12caller-fact/12model-constraint.
Contract đã chọn [typed clarification](../docs/specs/t135-typed-clarification-wire-v1.md)
theo ADR0095. Một private wire, không thêm reviewer hoặc đổi verifier cũ;
T136 phải có source-reference-only control bên cạnh LEGACY để đo phần mới.
T135C/D đã có3109rootPASS/RuffPASS/mypy268PASS/BookRAGPASS,0newinference;
[report](../docs/operations/t135-clarification-bottleneck-20261015.md) ghi cả
historical-test failure và sửa fixture bằng archived hashes, không hạ guard.
T136A đã chuẩn bị24cases/48frames từ existing source builder, chọn adjudication
vì judge chưa qualified. [ProtocolT136](../docs/evaluation/t136-typed-clarification-controls-v1.md)
144workflow/4608Qwencap/0judge được user duyệt16/10; kiểm runner/order/cap/
all-observed safety trước freeze/reservation/live. Không tự mở T137.

A. **Accounting nguyên nhân:** rà đủ54 lỗi bằng raw attempts và validators,
ghi run/method/family/stage/response hash, code lỗi gốc, pending facts, evidence
và nơi fail. Một cause chính mỗi workflow để không đếm đôi; cho phép tags phụ.
Tách JSON syntax/shape/domain/source binding/missing-fact decision/UNKNOWN.
Đối chiếu các lượt thành công cùng contract và các nhánh tạo73no-draft; đây là
replay/exposed development, không là thí nghiệm xác nhận trên54câu độc lập.

Acceptance A: bảng54/54 không trùng/bỏ sót, giải thích tally55ERROR/73no-draft;
mỗi nhận định cause có output/validator witness hoặc UNKNOWN, không chỉ tên
public error. Verification: đối chiếu raw ledger/hashes và replay parser/domain
checks offline bằng entrypoint/module hiện có. Chưa cần gọi model để phân loại.
Report dự kiến `docs/operations/t135-clarification-bottleneck-20261015.md` và
ledger dẫn xuất/hash tại `tmp/t135/`; chỉ tạo khi có dữ liệu thật.

B. **Chọn một hypothesis:** chọn cause có số ảnh hưởng lớn được A xác nhận,
nêu số lỗi liên quan, cơ chế và counterexamples. Đối chiếu T121B source-reference
và T130C/T134 ANSWER_LED trước chọn; thay tên hoặc rút prompt không đủ là cơ chế
khác. Contract xác định missing facts, legal-source requirements và malformed
output khác nhau; không coi lỗi model là thiếu căn cứ. Không cam kết một fix
giải quyết toàn bộ reasoning/omission. Nếu không có cause đủ căn cứ, chốt
diagnostic/UNKNOWN và trình quyết định, không tự mở nhiều can thiệp.

Acceptance B: ma trận failure→cause→một intervention→test→metric, impact/rollback,
source ownership và caller map rõ. Hướng ưu tiên chưa trở thành contract runtime
chỉ vì xuất hiện trong kế hoạch. Nếu thay gate/contract nghĩa, phải ghi quyết
định cụ thể theo ADR/spec và quyền hiện hành trước khi triển khai consumer.

C. **Prototype tại owner chung:** dùng output đã lưu làm test RED; bổ sung
biến thể câu/nguồn không chứa case ID để tránh vá theo ví dụ. Owners cần đối
chiếu: `workflow/clarification.py`, `workflow/engine.py`, provider/schema callers
thực tế; tìm factory/common baseline/API/repair trước sửa, không mặc định cần
đổi tất cả. Mỗi slice chỉ sửa owner/test liên quan; lỗi phát hiện gắn T135,
không tạo task nghiên cứu mới cho từng helper.

Acceptance C: true missing facts vẫn được hỏi, dữ kiện đã có không hỏi lại;
điều kiện nguồn/citation/phép tính được bảo toàn, error có đúng mã miền. Cùng
fix cho Hybrid/Hierarchy/common baseline, không sao chép logic theo method.
Không bypass release hoặc chuyển validation failure thành ANSWER.

D. **Checkpoint kỹ thuật:** regression hợp đồng qua analysis/pending facts→
router/retrieval→grounded clarification→generation→verifier→repair→API;
các đường không đổi kiểm parity/mocks.
Verification dùng focused tests trong `packages/rag_engine/tests/workflow/`,
common baseline tests hiện có, root theo impact, Ruff/mypy theo package README;
fresh `--basetemp=tmp/t135/pytest-<checkpoint>` khi default tmp bị ACL. Không
network trong unit tests. Kiểm config/profile/default/source ownership/hash/diff;
technical PASS không là source-correct PASS hay quyền promote.

## 4. Mốc T136 — Kiểm độ đúng chung

A. **Chuẩn bị phép chấm**, kế thừa T132B/T116 đang QUALITY_OPEN, có thể làm
offline khi T135A/B xong. Kiểm các saved judge inputs, calibration và AI source
review hiện có trước quyết định qualification hay adjudication. Không mở lại
failed judge profiles hoặc đổi nhãn để hợp điểm. Controls phải có câu trả lời
đúng/sai, đủ/thiếu dữ kiện, điều kiện/ngoại lệ, tính toán và câu ngoài phạm vi;
chọn theo source obligations, ghi exposure/family, khóa labels trước live.

B. **Kiểm candidate so LEGACY với baseline**, phụ thuộc T135D PASS. Một batch
controls paired: cùng question/evidence/decoding giữa old/candidate trong mỗi
retriever; không ép các retriever có cùng evidence. Freeze cả control payloads,
code/config/source/model/sample/order/caps/deadline/gates trước network.
Kiểm cả hỏi thừa, falseabstention, omission/unsupported release, arithmetic,
schema/error và sửa đáp án, không chỉ đếm ANSWER. Rà nguồn mọi output controls,
lưu PRE/POST/trace/errors/usage và binding hashes, giữ failed/unpaired/NOT_RUN.

C. **Disposition một lần:** báo source-correct paired gain/regression và safety.
Gate định lượng/gain/tolerance và thống kê phải chốt trước live theo contract;
không hạ quality bar cũ hoặc chọn ngưỡng sau output. Confirmed unsupported
candidate release là stop để audit theo protocol; không promote. Nếu FAIL,
đóng cycle/giữ OFF và báo nguyên nhân, không nối prompt sweep/repair loop mới.
Nếu PASS mới chọn pipeline cho T137. Judge chưa qualified thì điểm vẫn
provisional và kết luận cần adjudication nguồn đã định trước; không ghi T116
hoàn tất chỉ vì parser hoặc agreement trên NO_ANSWER cao.

Acceptance T136: có reconciliation đủ outputs/counters/source decisions và
parity common baseline; kết luận giữ/bỏ có nguồn kiểm, phân biệt sửa kỹ thuật
với tăng độ đúng. Không lấy tăng số ANSWER hoặc giảm ERROR làm nghiệm thu duy nhất.

Supporting prerequisite: nếu tái dùng `_gate_b`/report owner của T134 phải test
và sửa đếm unsupported ở unpaired slot trước freeze mới. Raw T134 giữ nguyên;
đã reconcile observed1/raw0. Đây là lỗi accounting, không là can thiệp chất lượng.

## 5. Mốc T137 — Đo lợi ích riêng của Adaptive

A. Phụ thuộc T136C PASS: freeze N=native Hybrid,H=Hybrid nội bộ,T=Hierarchy,
A=Adaptive router thật trên cùng common pipeline được kiểm, corpus/model và
context budget. Định nghĩa primary retrieval/POST metrics, paired family unit,
uncertainty/multiple comparisons, effect/tolerance và live envelope trước output.
Không mặc định tái dùng sample50 như held-out; kiểm exposure và phân biệt
development/internal evaluation với dữ liệu xác nhận độc lập.

B. Theo protocol mới: smoke đạt parity/hạ tầng mới matrix; lưu selected raw
context và context sau gate, retrieval scores, drafts/PRE/POST và errors,
router decisions, calls/tokens/time. Chấm saved outputs bằng judge đã chọn,
source audit mù tên method trước unblind theo kế hoạch. Giữ ERROR trong mẫu số,
không retry wholecase hoặc rejudge chọn lọc để cải thiện kết quả.

C. Báo A−N/A−H/A−T, H−T và N−H cùng uncertainty. N−H gồm khác biệt đơn vị/
implementation, không gọi là riêng fusion effect. Common pipeline gain và
branch/router gain báo riêng; muốn so old/new lấy batch paired đã freeze,
không trừ hai run khác điều kiện. Oracle hậu nghiệm chỉ nêu dư địa chọn nhánh.
Retrieval thắng hoặc POST thắng phải chỉ rõ metric và kiểm chiều còn lại;
CI chưa đủ thì kết luận inconclusive, không hứa Adaptive sẽ thắng.

Acceptance T137: đủ denominators/seals/replay/source audits và keep/drop decision.
Nếu T không có lợi ích bổ sung hoặc router không khai thác được, báo đúng giới
hạn; chỉ trình cải tổ mới khi có bằng chứng, không tự nối thêm cơ chế. Sau chọn
cấu hình mới tiếp T121 final freeze/T122–T126. N/H/T/A là ablation, final vẫn
cần B1 Dense/B2 Hybrid/B3 Graph/Ours theo phạm vi khóa luận đã chốt.

## 6. Timebox và bàn giao liên tục

Dự kiến một vòng 5–8 ngày làm việc: T135A/B khoảng1ngày, implementation/tests
khoảng2ngày, controls/đánh giá1–2ngày, đo/decision1–3ngày; là ước lượng lập kế
hoạch, không phải deadline hay budget live. Checkpoint nội bộ không cần user
nhắn “tiếp tục” khi dependency và quyền còn đủ. Bất kỳ thay đổi có ảnh hưởng
nào cập nhật plan/todo trong cùng slice trước chạy bước phụ thuộc.

Hết timebox mà chưa xác định được cause/candidate hoặc controls FAIL thì bàn
giao evidence, phần chưa biết và quyết định cần chốt; không tự gia hạn bằng
task con. T125B/T126A có thể viết phương pháp/tái lập từ kết quả đã có, không
ghi thành tích thắng chưa đo. T135 đã hoàn tất implementation/regression offline;
T136 bounded live đã đóng QUALITY_FAIL theo report16/10, T137 measurement chưa
chạy/blocked. Không xem fullcontrols hoặc quality acceptance đã đạt.
