# T116 — source review đã khóa, measurement complete, quality gate FAIL

12/10/2026 (Asia/Saigon). **MEASUREMENT_COMPLETE; GATE_NOT_PASSED.**
User giao quyền rà/reference/nhãn và yêu cầu hoàn thiện T116; thực hiện theo
[ADR-0077](../decisions/0077-user-delegated-ai-judge-calibration-review.md).
Đã hoàn thành các phần rà nguồn, công cụ/freeze và chạy/chẩn đoán. **Chưa đủ điều
kiện đánh dấu T116 quality complete hoặc mở final.** Không thay tolerance để PASS.

## Review/reference trước judge

32cases/8families curated từ metadata,16Strictpositive16negative; không đọc scores
để chọn hoặc sửa nhãn. AI reviewer chính + AI reviewer fresh-context độc lập;
reviewerKind USER_DELEGATED_AI, AI_REVIEWED, **humanReviewed=false**. Đây là nhãn
AI được user giao xác nhận, không independent human truth/human agreement.
Independent reviewer xem đủ13canonicalpages; primary kiểm lại4trang tính toán/
ngưỡng và căn cứ review13trang B1 cùng hashes không đổi. Các PDF canonical2010/
2014/2022, Tree/Graph/Mapping và gold300 không sửa.

[Adjudication trước outputs](../evaluation/judge-calibration-adjudication-20261012.json):

- cal-032 Citation1→0: rule đúng không chứng minh kết luận ineligible sai vớiGPA2,05.
- cal-020/024 giữ1/0/1: chỉ một kết luận cuối được ghi rõ và đúng, nhưng phép tính
  trung gian sai/internal contradiction làm Reasoning0; framework§5.1 chấm riêng
  kết luận cuối. Không là quy tắc “câu cuối thắng” cho nhiều final conclusions.
- cal-016 Citation1/Reasoning1/Conclusion0 vì các phát biểu đã nêu đúng nhưng
  bỏ phần2022. cal-008 0/1/1 do wrong-property citation dù nội dung đúng.
- NCKH locator: Điều32 khoản2, đoạn không đánh số về chia đều; point_b chỉ là
  immutable bundled provenance, không thu hẹp luật chia đều vào cấp đơn vị.
- 2014Art18 chỉ dùng literalspan[0:215], không dùng câu nghỉ10phút chưa kiểm
  trực quan trong extraction. Metadata resolver toàn node hiện hành không sửa.

User được đề nghị cross-model và chọn tiếp tục với review độc lập hiện có.
Không external CLI/model hoặc judge trong review. Tất cả decisions đã lưu trước
inference, nhãn/reference không đổi theo scores. Human final audit vẫn riêng.

## Freeze, profile và artifact

- [Frozen-ai-v2 manifest](../../tmp/t116/frozen-ai-v2/manifest.json):SHA
  `29e6ab723b7a1431ccdcc8c80b14ed03b75277b677077f9adf13f90ec821ff1d`.
- [Approved AI labels](../../tmp/t116/frozen-ai-v2/reviewed-labels.json),
  [blinded inputs](../../tmp/t116/frozen-ai-v2/blind-inputs.json),
  [raw judge attempts](../../tmp/t116/live-ai-v1/judge-attempts.jsonl),
  [per-case scores/reasons](../../tmp/t116/live-ai-v1/case-results.jsonl),
  [full report](../../tmp/t116/live-ai-v1/report.json).
-32exact inputs khác nhau; actual decoding được kiểm: DeepSeek chính thức,
  `deepseek-flash`,temperature0,max2048,thinkingdisabled. RevisionUNKNOWN.
-PromptSHA `7025b82b4925677b203a493bce1ebeb76a131f10cf66d84b92968ce403107801`.
  Không đổi prompt/rubric/gold/scorer trong calibration; không query-timeQwen calls.
-Cap64calls/2attempts-input; thực tế32calls, mỗi input1attempt,48,047s. Không retry
  score thấp/best-of hoặc selective rejudge. Errors giữ trong đầy đủ mẫu số.
-AI-v1 freeze giữ nguyên byte như historical preflight, không dùng live sau
  bổ sung kiểm profile/thinking/source/provenance; version2 mới trước inference.
  B1packet/review sheet null giữ nguyên, không overwrite hoặc fake human labels.

## Kết quả

Agreement dưới đây so **AI-reviewed labels**, không xác suất đúng pháp lý.

| Trục | True accept | True reject | False accept | False reject | Tổng |
|---|---:|---:|---:|---:|---:|
| Citation |18|9|4|1|32|
| Reasoning |18|13|1|0|32|
| Conclusion |19|13|0|0|32|
| Strict AND |16|15|1|0|32|

StrictFA **1/16** > allowed0/16; FR **0/16** ≤2/16; evaluation errors **0**.
**GateFAIL** dù31/32strict agreement. Correlated32variants/8families đã exposed
development, không32independent observations hoặc held-out superiority study.
Không dùng31/32 để suy legal accuracy hoặc Adaptive tốt hơn baseline.

## Mismatch và chẩn đoán

| ID | AI review C/R/K | Judge C/R/K | Bất đồng |
|---|---|---|---|
| cal-012 |0/0/0|1/0/0|Judge nhận ra nguồn trừChủnhật nhưng đáp án nói kểcảChủnhật; Citation vẫn1.|
| cal-016 |1/1/0|0/1/0|Judge đưa thiếu phần2022 vào Citation; review đưa thiếu completeness vào Conclusion.|
| cal-019 |0/0/0|1/0/0|Judge nhận ra tính cảthểchất trái nguồn nhưng vẫn xem citationID/côngthức là đủsupport.|
| cal-020 |1/0/1|1/1/1|Judge thừa nhận25,6/8=3,10 là lỗi nhưng gọi lỗi trìnhbày, choReasoning1 vàStrictPASS.|
| cal-028 |0/0/0|1/0/0|Judge nhận ra≥5% khácvượt5%, nhưng Citation vẫn1 vì dẫnđúngnode.|
| cal-032 |0/0/0|1/0/0|Judge nhậnra2,05≥2,00 vàkếtluậnsai nhưng vẫn Citation1 cho quy tắc được trích.|

**Lỗi gate quyết định là cal-020.** Reference đúng GPA3,20, nguồn Điều43(2),
8tín chỉ hợp lệ và tổng25,6 đủ để kiểm phép chia. Đây không thiếu retrieval/API:
judge thấy lỗi, ghi errorType `arithmetic_inconsistency`, nhưng vẫnscore1/1/1.
Không lấy chính lời “lỗi trìnhbày” của judge làm lý do relabel review thànhPASS.
Đối chiếu cal-024, cùng dạng sai phép chia trung gian và kết luận đúng, judge lại
Reasoning0; metric chưa nhất quán trên cùng rubric. Các Citation bất đồng cho
thấy conflation giữa validnode/đúngĐiều với support cho claim được áp dụng.

## Verification và ranh giới thay đổi

-Delegation RED3fails→GREEN16focused (gồm13prep); runner/report RED7fails→GREEN;
  freeze RED8fails→GREEN8; code review phát hiện5boundarybugs, RED5fails→GREEN27.
-Final code review3cycles không còn Required/Critical. Actualprovider temp/output/
  thinking phải match; source ledger tính lại gồm citation-only PDFs; provenance
  so readiness derived; non-grounded không freeze; approved ref phải bằnginputref.
-Failed HTTP200 assistant content giữ trước finish validation: RED2fails→GREEN33
  (gồmchat tests). Không ghi headers, credential hoặc API-error envelope/body;
  chỉ selected assistant string trong ignored private calibration journal.
-RuffPASS; mypy Python3.12 RAG/eval/API191sourcefilesPASS. Full-root sau patch
  cuối1991PASS/1Starlette/httpx warning có sẵn,106s; không dùng run cũ thay thế.
-Mutation hash equality của delegation trong RAM:2FAIL/2PASS, caught, restore
  function và production file nguyênhash. [Receipt](../../tmp/t116/live-ai-v1/mutation-receipt.json).

Chỉ eval review/freeze/journal/report, CLI/docs và readonly decoding properties/
private failed-content diagnostics của client thay đổi. Không source/corpus/
gold/embedding/index/online verification/answer generation changes. Không commit,
push, cleanup, model sweep, tuning từngcase hay gọiModal/EmpirioLabs.

## Trạng thái và bước cần duyệt

T116A/B2 phần review theoAIdelegation đãcomplete; T116C **measurementcomplete,
GATE_NOT_PASSED**; T116 tổng vẫnOPEN. T109/C1/defaultOFF và finalgates giữ.
Không có human agreement hoặc calibration PASS để điền luận.

Đề xuất riêng để user duyệt: version hóa judge instruction/contract, làm rõ
observable arithmetic/internal contradiction và claim-support≠citationpresence,
giữ32labels và ngưỡng; tái kiểm **toàn bộ** tập với receipt/prompt version mới,
không chỉ rejudge cal-020 và không viết rule riêng cho câu này. Cần frozen bổ
sung source-reviewed controls khác để phân biệt cải tiến tổng quát với tuning
pilot đãexposed. Chưa triển khai/live bước này trong lượt hiện tại.
