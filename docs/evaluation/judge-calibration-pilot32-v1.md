# T116B — pilot32 calibration đã duyệt thiết kế/tolerance

12/10/2026. User trả lời **“Đồng ý đề xuất để chuẩn bị và rà nguồn”** cho32đáp án,
ít nhất8families,16Strict-correct/16Strict-incorrect,0false accept, tối đa2false
reject/16 và0evaluation errors. **DESIGN_APPROVED; HUMAN_LABELS_PENDING; NOT_RUN.**
Không là quyền judge live, chuẩn học thuật hay chứng nhận legal accuracy.

## Sampling/authoring trước judge

- Chọn ít nhất8families theo metadata/topic/version/source coverage, không scores
  hoặc method thắng. Dự kiến4variants/family,2positive2negative, người rà chốt nhãn.
- Có direct/applicability, comparison, condition/exception, arithmetic/exact
  boundary, permission vs approval, wrong-property citation và false abstention.
  Không chỉ negatives citation không tồn tại, khiến guard Citation=0 tự bảo đảm
  Strict0 mà không kiểm năng lực judge thực tế.
- Positive inputs không copy2lần để đủ16; exact-input dedupe ADR-0055 giữ mapping
  mọi rows/families. Biến thể cùng family không là32quan sát độc lập.
- Chỉ3canonicalPDFs, source/page hashes hiện hành; không sửa gold300 theo scores.
  Seed7items/2families đã debug chỉ khởi động review, không counted như đủ32.
  Synthetic permission fixture ngoài corpus không đưa vào legal calibration.

## Nhãn human và gate

Người rà xác nhận reference và gold evidence/canonical pages, applicability,
conditions/exceptions, answer và citation. Điền reviewer/status/input/reference/
source hashes trước API. Ba axes0/1 độc lập; Strict=AND. Balance16/16 nói về
Strict, không buộc từng axis cùng balance hoặc cùng nhãn. Verifier PASS/judge
score không là human truth; không relabel method thua sau outputs.

- Strict false accept: judgeStrict1/humanStrict0 = **0/16**.
- Strict false reject: judgeStrict0/humanStrict1 = **≤2/16**.
- **0evaluation errors**, đủ32rows/ít nhất8families/human balance16/16.
- Error=INCOMPLETE, không drop/default0 hoặc retry chọnPASS. Axis confusion/
  false accept/reject/source disagreements báo riêng; không tự tạo axis threshold.
- Nongrounded axesN/A ngoài32. Grounded no-answer dùng local NO_ANSWER guard,
  không giả đã inference hay đo năng lực judge LLM trên ca không có answer.

Mẫu nhỏ/correlated:0false accept/16 không bảo đảm rate0% ngoài tập. Gate feasibility
phát triển, không legal certification; final vẫn cần reviewed held-out benchmark
và human random/targeted audits. RevisionUNKNOWN, rubric/config giữ nguyên.

## Các lát còn lại

T116B1 metadata-only family selection/saved drafts + proposed variants/QC;
B2 người rà chốt32references/axes/source records, freeze trước model outputs;
T116C cần **live opt-in riêng**, cap/dedupe/retry/error policy khóa trước calls.
GateFAIL không tự đổi threshold/model/mẫu. Judge official DeepSeek/deepseek-flash/
temperature0/max2048; query-time Qwen4B giữ. Không fine-tune/ACD/Modal hoặc judge online.
