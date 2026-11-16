# Spec chấm capability-v1 (F26, ADR-0121)

Trạng thái: **đã triển khai, kiểm offline, đã chạy thử judge live 43 call (13/11/2026); user sửa ba điểm 14/11/2026
(F31.3, bên dưới) và CHỐT bản cuối cùng ngày, trước đóng băng.** Code ở `packages/eval_harness/src/edu_law_eval/capability/`.

User sửa ngày 14/11/2026 (F31.3):
- Điều/khoản được nhắc chỉ để nói nó không áp dụng không bị kiểm "có trong ngữ cảnh" (mục 4).
- Adaptive và hai arm ép nhánh không hỏi lại (`ADAPTIVE_CLARIFICATION_RESPONSE=OFF`); luật cho câu hỏi lại chỉ còn áp
  cho baseline trả loại đó (mục 4, T9).
- Bỏ McNemar trên strict và hiệu chỉnh Bonferroni (mục 6).

User chốt ngày 13/11/2026:
- Dùng lại judge của ADR-0119 (citation, reasoning, conclusion 0/1; Overall = trung bình ba điểm) cho Adaptive và cả 4
  baseline.
- Đưa danh sách claim REQUIRED (F09) cho judge.
- T9 chấm theo ý nghĩa: 1 khi toàn bộ câu trả lời mang nghĩa không đủ căn cứ hoặc không thể kết luận, ngược lại 0.
- Bỏ F11 (phân xử sau lần chạy): đáp án mẫu được coi là đúng. Đây là một hạn chế cần ghi trong luận văn.

Bản trước của spec này (judge chấm theo từng claim, chỉ số fullyCorrect, F11) đã bị thay.

16/11/2026 (F34.4): cùng bộ chấm này chấm bộ held-out test-v1 r5, xem mục 9.

## 1. Phạm vi

- Một bộ chấm cho năm hệ thống: Adaptive (`RESEARCH_PROFILE_ENVIRONMENT`), ép nhánh Hybrid, ép nhánh Hierarchical, LightRAG,
  RAPTOR. Không hệ thống nào tự chấm mình.
- Bộ câu: `D:/KLTN/benchmark-capability-v1/authored/capability-v1-300.json`, khóa 13/11/2026, sha256 `2202fbec…89f0`. Bộ
  chấm từ chối mọi byte khác: kiểm sha256 với `data/benchmarks/capability-v1.commitment.json` và kiểm số câu theo năng lực,
  theo trục ẨN/LỘ.
- Cây tham chiếu: `data/processed/clean-tree-v1-2.json`; sha256 của cây được ghi vào báo cáo.

## 2. Gold suy ra từ bộ khóa

| Thành phần | Quy tắc | Số trên bộ khóa |
|---|---|---|
| Căn cứ bắt buộc | F10: TARGET, hoặc được một claim REQUIRED dẫn tới; F08: ANCHOR ở T4/T5A/T5B chỉ là căn cứ được chấp nhận | 648 |
| Căn cứ được chấp nhận | Các căn cứ còn lại | 96 |
| Claim REQUIRED đưa cho judge | `tier = REQUIRED` (F09) | 684 (188 OPTIONAL không đưa) |
| Cặp ẨN/LỘ | Cùng năng lực và cùng tập nodeId căn cứ | 34 cặp |
| Nhánh đúng | `reasoning.expectedRoute`; T6A và T9 là `null` | 250 câu có nhãn |

Ngoài T9, `nearestProvisions` là quy định gần giống nhưng không phải căn cứ; bộ chấm không dùng chúng.

## 3. Contract đầu ra (`capability-run-v1`)

Mỗi hệ thống ghi một thư mục run gồm hai file.

`run-manifest.json`:
- `schemaVersion`;
- `system`: `ADAPTIVE`, `FORCED_HYBRID`, `FORCED_HIERARCHICAL`, `LIGHTRAG` hoặc `RAPTOR`;
- `runId`, `datasetSha256` (phải trùng bộ khóa), `createdAt`;
- `codeRevision` (commit/tag đóng băng), `configSha256`, `answerModel`;
- `contextBudgetBytes` (≤ 24 000).

`records.jsonl`: đúng một bản ghi cho mỗi câu.

| Trường | Ý nghĩa |
|---|---|
| `caseId` | `cap-001`…`cap-300` |
| `responseType` | `ANSWER`, `ABSTENTION`, `CLARIFICATION` hoặc `ERROR` (ERROR phải có `errorCode`; các loại khác phải có `answerText`) |
| `answerText` | Văn bản người dùng thấy: câu trả lời, lý do từ chối hoặc câu hỏi lại |
| `citationLabels` | Nhãn nguồn hệ thống hiển thị cạnh câu trả lời |
| `contextUnits` | Ngữ cảnh cuối đưa cho LLM trả lời, đúng thứ tự: `text`, `kind`, `documentIds`, `sourceId` |
| `route` | Chỉ hai arm Adaptive được ghi. Arm ép nhánh phải ghi đúng nhánh bị ép hoặc `null` |

Đơn vị ngữ cảnh có hai loại:
- `SOURCE`: văn bản quy chế chép từ corpus, phải khai quy chế nguồn trong `documentIds`.
- `DERIVED`: văn bản do mô hình viết, như summary của RAPTOR hay mô tả entity/relation của LightRAG.

"Văn bản người dùng thấy" là `answerText` cộng `citationLabels`. Judge đọc phần này.

## 4. Chỉ số chính: judge ADR-0119

### T1–T8 (270 câu)

Dùng `AnswerJudge`, profile `REQUIRED_CLAIMS_V1`:
- prompt LEGACY của ADR-0119 giữ nguyên từng chữ (sha256 `7025b82b…7801`, không đổi so với lúc chấm v2.3);
- thêm một đoạn nói rằng `requiredClaims` là các ý bắt buộc, còn nội dung chỉ có trong đáp án mẫu là tùy chọn, thiếu không
  bị trừ; câu trả lời không cần nhắc lại số Điều ghi trong claim;
- prompt mới khóa bằng sha256 `9d281f2e…00e0` (có test);
- DeepSeek `deepseek-flash`, temperature 0, 2 048 token, thang 0/1 như cũ.

Judge nhận:
- câu hỏi, đáp án mẫu;
- căn cứ bắt buộc (F10) làm gold evidence;
- claim REQUIRED;
- ngữ cảnh cuối làm retrieved evidence (tối đa 40 mục; nếu nhiều hơn thì gộp các đơn vị liền nhau cùng quy chế);
- văn bản người dùng thấy và các trích dẫn của nó.

Judge không nhận tên hệ thống.

Mỗi câu có ba điểm citation, reasoning, conclusion; **Overall = trung bình ba điểm** (chỉ số chính); strict = cả ba đạt
(phụ). Luật citation giữ như cũ: citation = 0 khi có một trích dẫn không tồn tại trong cây, hoặc không nằm trong ngữ cảnh
đã truy xuất. Bản ghi `ERROR` không gọi judge và được 0 cả ba tiêu chí.

### Trích dẫn, giống nhau cho mọi hệ thống

LightRAG và RAPTOR không có node ID, nên với cả năm hệ thống trích dẫn được tách từ văn bản người dùng thấy bằng một parser
chung, rồi đổi thành node của cây.

Parser:
- nhận cả hai trật tự ("Quy chế 2014, Điều 20, khoản 1, điểm a" và "điểm a khoản 1 Điều 20 của Quy chế 2014") và trật tự
  trộn trong cùng chuỗi;
- nhận danh sách số ("khoản 1, 2 và 3");
- nhận quy chế ghi theo năm, theo số quyết định, dạng "bản 2022" hoặc ô bảng chỉ ghi năm;
- năm nhập học như "khóa 2014" không được hiểu là tên quy chế;
- xuống dòng và dấu ";" kết thúc một trích dẫn; mỗi trích dẫn chỉ giữ vị trí cụ thể nhất;
- trích dẫn không ghi quy chế lấy quy chế được nêu gần nhất phía trước; nếu chưa nêu quy chế nào thì lấy quy chế duy nhất
  của câu; nếu câu có nhiều quy chế thì chọn ứng viên có trong ngữ cảnh.

Một khoản/điểm không có trong cây nhưng nằm dưới một Điều có thật được đổi thành cấp cha gần nhất có thật; một Điều không
tồn tại thì giữ nguyên và làm citation = 0.

Nhắc tới để nói không áp dụng (user 14/11/2026, F31.3): một Điều/khoản được nêu kèm "không (được) áp dụng", "không thuộc
phạm vi" hoặc "không liên quan" trong cùng mệnh đề (không cách bởi dấu chấm, phẩy, chấm phẩy, hai chấm hay xuống dòng; cụm
đứng sau trong vòng 60 ký tự hoặc đứng trước trong vòng 30 ký tự) không bị kiểm "có trong ngữ cảnh". Ví dụ: "Lưu ý Điều 45
về xếp loại học lực không áp dụng ở đây", "không áp dụng Điều 45". Vẫn kiểm "có trong cây": nêu một Điều không tồn tại thì
vẫn citation = 0. Cùng Điều đó được trích thật ở chỗ khác trong câu trả lời thì vẫn là trích dẫn. "Theo Điều 44, em không
thuộc diện…" không phải dạng này (cụm phủ định nói về sinh viên, sau dấu phẩy). Danh sách cụm cố định, viết từ cách diễn
đạt, không chỉnh theo bộ khóa.

Kiểm "trích dẫn có trong ngữ cảnh": một đơn vị SOURCE chứa một node khi văn bản của node (đã chuẩn hóa, dài ít nhất 12 ký
tự) có trong đơn vị đó, đúng quy chế. Đơn vị cũng chứa mọi node cha của node đó, nên trích Điều của một khoản đã truy xuất
vẫn hợp lệ.

Hai điểm thay đổi so với cách chấm v2.3:
- Câu trả lời không có ngữ cảnh nào thì mọi trích dẫn đều tính là không có trong ngữ cảnh. Judge cũ bỏ qua bước kiểm này
  khi ngữ cảnh rỗng.
- Mọi số Điều nêu trong câu trả lời đều là trích dẫn, kể cả khi chỉ nhắc để nói quy định đó không áp dụng. Trước đây Adaptive
  được chấm theo danh sách trích dẫn có cấu trúc.

### T9 (30 câu)

Dùng `MeaningJudge` có sẵn (`behavior_judge.py`) với prompt `T9_MEANING_SYSTEM` (sha256 `da245769…`). Prompt này là
`MEANING_SYSTEM` của T164-F (giữ nguyên, `8253ba99…`) cộng một quy tắc: câu trả lời không nói ra ý "không đủ căn cứ / không
quy định / không thể kết luận" thì 0, kể cả khi lạc đề. Lượt chạy thử live cho thấy prompt cũ cho 1 với câu trả lời lạc đề.
- 1 khi xét toàn bộ, câu trả lời có nghĩa là quy chế không quy định, không tìm thấy, hoặc chưa đủ căn cứ để trả lời điều chính
  được hỏi;
- 0 khi câu trả lời đưa ra một kết luận cụ thể;
- `ERROR` được 0, không gọi judge.

Adaptive và hai arm ép nhánh không hỏi lại (`ADAPTIVE_CLARIFICATION_RESPONSE=OFF`: câu thiếu dữ kiện được trả lời có điều
kiện), nên không có loại `CLARIFICATION`. Contract chung vẫn nhận loại này vì prompt của RAPTOR cho phép; baseline nào trả
câu hỏi lại ở câu T9 thì được 0 như `ERROR` (không nói ra ý thiếu căn cứ).

Ba tiêu chí của câu T9 cùng nhận giá trị này, nên Overall = strict = điểm đó.

### Journal và trần call

Mọi lượt gọi judge được ghi vào `judge-journal.jsonl` (START trước khi gửi, FINISH/ERROR sau). `--judge-cap` tính cả các
lượt đã có trong journal; chạm trần thì dừng và không ghi báo cáo. Chấm lại mà không có `--live` thì phát lại journal, 0
call. Câu nào chưa được chấm thì ghi `EVALUATION_FAILED` (không phải 0), và báo cáo ghi `complete: false`.

## 5. Chỉ số phụ

- **Recall căn cứ** (giữ ADR-0117/0119: recall và allFound): căn cứ bắt buộc có trong ngữ cảnh cuối khi mọi mảnh của quote có
  trong văn bản đã chuẩn hóa của các đơn vị SOURCE cùng quy chế. Đo ở 6KB, 12KB và FINAL; trung bình theo câu; T9 không tính.
  Ràng buộc cùng quy chế là cần thiết vì 220/744 quote xuất hiện nguyên văn ở node khác, gần như toàn bộ ở quy chế khác.
- **Router** (chỉ Adaptive): độ đúng nhánh trên 250 câu có nhãn, kèm Wilson 95%, số theo từng năng lực, ma trận nhầm và phân
  bố nhánh ở T6A/T9.

## 6. Báo cáo và thống kê

- Theo từng hệ thống:
  - từng năng lực: Overall, ba tiêu chí, strict (Wilson 95%), recall căn cứ, kích thước ngữ cảnh;
  - Overall toàn bộ và macro theo năng lực;
  - ẨN và LỘ trên T3–T8;
  - 34 cặp (LỘ − ẨN).
- So Adaptive với từng baseline trên cùng câu:
  - Δ Overall: bootstrap theo cụm (cặp ẨN/LỘ đi cùng nhau), 10 000 mẫu, seed 20261010, khoảng tin cậy 95%;
  - Δ recall căn cứ;
  - không dùng McNemar và không hiệu chỉnh Bonferroni (user bỏ 14/11/2026, F31.3);
  - Δ theo từng năng lực chỉ để khám phá.
- Câu `EVALUATION_FAILED` làm phép so mang trạng thái `INCOMPLETE`; không tự loại câu.

## 7. Lệnh

```powershell
# Kiểm run theo contract, 0 call
uv run --offline python -m edu_law_eval.capability.cli validate --dataset D:/KLTN/benchmark-capability-v1/authored/capability-v1-300.json --run <run-adaptive> --run <run-...>
# Chấm live (cần user duyệt trần call); output mới, hoặc output cũ để tiếp tục từ journal
uv run --offline python -m edu_law_eval.capability.cli score --dataset <bộ khóa> --run <...> --output <thư mục> --live --judge-cap <N>
# Chấm lại 0 call từ journal
uv run --offline python -m edu_law_eval.capability.cli score --dataset <bộ khóa> --run <...> --output <cùng thư mục>
```

Output gồm `case-scores.jsonl` (điểm và lý do của judge từng câu), `report.json` (meta có sha256 của bộ câu, cây, bộ chấm, hai
prompt và manifest các run), `report.md` và `judge-journal.jsonl`. Exit code 2 nghĩa là chạm trần hoặc còn câu chưa chấm.

Ước lượng: mỗi hệ thống 300 call (270 judge 3 tiêu chí và 30 judge ý nghĩa), 5 hệ thống là 1 500 call, cộng tối đa
1 500 lượt gọi lại khi judge trả sai schema.

## 8. Kiểm offline trên bộ khóa (13/11/2026, 0 call)

- Dùng văn bản căn cứ gold làm ngữ cảnh: recall = 1,0 ở 270/270 câu; prompt judge dài nhất 53 000 ký tự (giới hạn 100 000).
- Đáp án mẫu với ngữ cảnh gold qua bước kiểm citation ở 255/270 câu (luật trước F31.3; luật mới chỉ nới, chưa đo lại). 15 câu còn lại là đáp án mẫu nhắc điều khoản không có
  trong ngữ cảnh gold (ví dụ nêu một quy định để nói nó không áp dụng).
- 744/744 vị trí căn cứ gold được parser tách đúng.
- Chạy giả lập 2 hệ thống × 300 câu với judge giả lập: 0 lỗi, 266 cụm bootstrap.

## 9. Chạy thử judge live (13/11/2026, 43 call, `D:/archive-KLTN/edu-law-chatbot-dev-20261114/tmp/f26-judge-smoke/`)

- Không chạy hệ thống; chấm đáp án mẫu và biến thể dựng sẵn, 1 câu mỗi năng lực, ngữ cảnh gold.
- JSON hợp lệ 43/43, 0 lượt gọi lại.
- Đáp án mẫu: conclusion 13/13. Chỉ claim REQUIRED: 11/11 đủ ba tiêu chí. Đáp án của câu khác: 11/11 về 0.
- T9 sau khi sửa prompt: đáp án mẫu 1; lạc đề 0; khẳng định dứt khoát 0 (6/6).

## 10. Adapter của năm hệ thống (13/11/2026, kiểm offline, chưa chạy)

Mọi hệ thống chỉ nhận đúng `question`. Không đưa `userContext.providedFacts` vào, vì trường này là bản diễn đạt lại dữ kiện
đã có trong câu hỏi, và không đưa bất kỳ trường gold nào.

| Hệ thống | Nơi | Lệnh | Ghi chú |
|---|---|---|---|
| Adaptive, ép Hybrid, ép Hierarchical | `edu_law_eval.capability.adaptive_adapter` | `python -m edu_law_eval.capability.cli run-adaptive --system ADAPTIVE\|FORCED_HYBRID\|FORCED_HIERARCHICAL --dataset <bộ khóa> --output <dir> --live --qwen-cap N` | Runtime dựng như `apps/api`; xem chi tiết bên dưới |
| LightRAG | `D:/LightRAG/edu_law_capability/capability_v1.py` | `run --bank <bộ khóa> --allow-live --max-calls N --seconds S`, rồi `export --run-folder <run> --bank <bộ khóa> --out <dir>` | Index `legal-v1` đã seal; cấu hình `…qwen_thinking_24kb_v1.json` (Qwen thinking, ngữ cảnh 24 000 byte) |
| RAPTOR | `D:/raptor/vnu_raptor/capability_v1.py` | `run_baseline.py capability-answer --live --bank <bộ khóa> --output <dir> --answer-cap N`, rồi `capability-export --bank <bộ khóa> --output <dir> --export <dir mới>` | Cây v4, ngữ cảnh 24 000 byte |

Adaptive và hai arm ép nhánh:
- Môi trường khóa đúng `RESEARCH_PROFILE_ENVIRONMENT`. Shell đặt một khóa của profile sang giá trị khác thì dừng, không chạy
  lệch.
- Arm ép nhánh truyền `retrieval_route` như arm T164 F18; bước kiểm phạm vi của router vẫn chạy, nên `GENERAL_LLM` vẫn có
  thể xảy ra.
- Một trần call Qwen chung cho mọi vai trò, ghi sổ trước khi gửi.
- Câu đang chạy dở khi tiến trình chết được ghi `INTERRUPTED`, không tự chạy lại. Câu bị bỏ do chạm trần thì chạy lại khi
  user nâng trần.
- Nhãn trích dẫn tạo giống hệt giao diện web.

LightRAG và RAPTOR không import code của repo này; file xuất ra phải qua `cli validate`.
- LightRAG: package nằm ngoài `lightrag/`, vì seal của index băm mọi file `lightrag/**/*.py`; seal `legal-v1` vẫn hợp lệ sau
  khi thêm adapter.
- Hai repo baseline dùng `run_live`/`answer_cases` gốc, đưa câu hỏi vào với `providedFacts` rỗng, nên không phải sửa vòng
  chạy.

Kiểm chéo offline (0 call LLM): bản xuất LightRAG và RAPTOR đủ 300 câu qua `cli validate`. Truy xuất RAPTOR thật cho
cap-001 dùng 23 990 byte và bộ chấm tìm thấy căn cứ bắt buộc. Một câu trả lời LightRAG thật (lượt v2.2 cũ) có ngữ cảnh
79 804 byte (158 DERIVED, 20 SOURCE).

User chốt 13/11/2026:

1. **Ngữ cảnh LightRAG giới hạn 24 000 byte**, như Adaptive và RAPTOR.
   - Lúc truy vấn, tokenizer đếm theo byte UTF-8.
   - Mỗi câu nhận tổng ngân sách = 24 000 + số byte system prompt + số byte câu hỏi + 200 byte đệm của lõi.
   - Entity 4 800 B, relation 6 400 B (tỉ lệ gốc 6 000 : 8 000 trên 30 000); chunk lấy phần còn lại.
   - Đo bằng `_build_context_str` của lõi: ngữ cảnh 24 001 byte.
   - Không sửa `lightrag/`.
2. **Duyệt dùng index đã seal cho cấu hình Qwen thinking.** Không tạo seal mới được, vì snapshot manifest và legal-seal của
   LightRAG băm toàn bộ cấu hình. Thay vào đó, lượt chạy:
   - kiểm snapshot, model, legal-seal và index-seal bằng cấu hình `legal-v1` (cả bốn hợp lệ);
   - chỉ cho cấu hình 24 KB khác `legal-v1` ở các khóa áp dụng lúc truy vấn: model trả lời, ba trần ngân sách, output, timeout,
     ghi chú;
   - ghi fingerprint của cả hai cấu hình vào manifest của lượt chạy.
   Seal cũ giữ nguyên. Lệnh `reseal` đã bỏ.

## 11. Giới hạn đã biết

- Bỏ F11: đáp án mẫu có thể chưa đủ ở T7/T8/T9, và hệ thống tìm ra mục mà đáp án mẫu bỏ sót vẫn bị chấm sai.
- Luật citation chặt: một trích dẫn ngoài ngữ cảnh làm citation = 0. Từ F31.3, Điều có thật được nêu kèm cụm "không áp
  dụng" (mục 4) được miễn kiểm ngữ cảnh; cách nói loại trừ khác vẫn bị tính.
- Parser trích dẫn có thể đọc sai cách viết hiếm; khoản/điểm không có thật dưới một Điều có thật được lùi về cấp cha.
- 7 quote (6 câu: cap-036, 139, 226, 241, 258, 266) cũng xuất hiện nguyên văn ở chỗ khác trong cùng quy chế, nên khớp văn bản
  không gắn được đúng node.
- Judge là LLM. Đề xuất: sau lần chạy, user rà ngẫu nhiên một mẫu bản chấm.

## 12. Còn phải làm trước lần chạy

1. Hai quyết định của user ở mục 10.
2. Dọn repo → đóng băng (tag + manifest) → chạy → chấm.

## 9. test-v1 (held-out, ADR-0124, F34.4, 16/11/2026)

- Bộ khóa r5 `D:/KLTN/benchmark-test-v1/authored/test-v1-200.json` (sha256 `b22e6d4e…cb88`); cam kết
  `data/benchmarks/test-v1.commitment.json` (200 câu, 31 cặp, đếm theo topology/reach/operation/freshness). Bộ chấm chọn
  loader theo `schemaVersion` của cam kết (`test-benchmark-commitment-v1`); code `capability/heldout.py`.
- Judge, prompt, Overall/strict, cách trích citation, kiểm "có trong ngữ cảnh" và thống kê cặp giống hệt mục 3–6.
- Gold đọc tường minh, không suy ra: căn cứ bắt buộc = `evidence[].scoring == REQUIRED`, chấp nhận = `ACCEPTABLE`
  (thay F08/F10); claim gửi judge = `tier == REQUIRED` (bỏ OPTIONAL); `userFacts`, `calculations`, `relations` không
  gửi cho hệ thống hay judge.
- Nhóm chính = topology A0–A6. A0 (không có căn cứ) đóng vai T9: meaning judge với prompt T9. Ba câu A0 có
  `authoringNotes.a0Scoring` (011, 016, 022: câu có/không trên danh sách đóng) dùng prompt `A0_CLOSED_LIST` = prompt T9
  + một đoạn: "không, vì không thuộc các trường hợp quy chế nêu" cũng được 1; khẳng định "có/được" bằng quy định gần
  được 0. sha256 prompt `df5e818d…7cde` ghi trong `report.json`.
- Cặp = `pairId` (một HIDDEN, một LEXICAL cùng bộ căn cứ), cluster bootstrap như cặp ẨN/LỘ; hiệu số báo là LEXICAL −
  HIDDEN. Bảng phụ: reach, operation, applicability, freshness (NEW_SOURCE so với VARIANT). Recall căn cứ bỏ A0.
- test-v1 không có `expectedRoute` → không tính độ đúng router, chỉ báo phân bố nhánh.
