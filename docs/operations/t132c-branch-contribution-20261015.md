# T132C — Phân rã đóng góp trên LEGACY và graph T128

15/10/2026. **COMPLETE_DIAGNOSTIC / NO_SUPERIORITY_ESTABLISHED.**

Adaptive chưa vượt Hybrid về hai metric chính. Đã hoàn tất phép đo có giới hạn,
không thêm can thiệp chất lượng. Điểm nghẽn chung sau truy xuất lớn hơn phần dư
địa chọn nhánh quan sát được. Không suy thành Adaptive không khả thi hoặc các
phương pháp tương đương.

## Điều kiện và thực thi

Theo [ADR0094](../decisions/0094-current-data-branch-contribution-measurement.md)/
[protocol](../evaluation/t132c-branch-contribution-v1.md): N=native Hybrid,
H=Hybrid nội bộ ép nhánh, T=Hierarchy ép nhánh, A=Adaptive router thật.
Cùng LEGACY common answer workflow, Qwen3.5-4B Empirio, temperature0,
thinking/webOFF, selected text≤36.000UTF8bytes. N/H/T khác đơn vị
chunk/article/family; N−H không cô lập riêng thuật toán fusion.

Giữ bundle `bookrag-aiteamvn-2048-v1-full-reviewed-20261015`, citation Tree
`clean-tree-v1-1.json`, AITeamVN revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568` (1024/L2/no-prefix/max2048).
Không rebuild embedding, sửa graph/gold/scorer/prompt/router/retriever hoặc
promote profile. ANSWER_LED_V1 vẫn OFF/INCOMPLETE; không chạy lại T130C.

| Batch | Đầu ra đã ghi | Physical calls | Hạ tầng |
|---|---:|---:|---|
| Smoke | 8/8 workflow | 39Qwen/cap256 | PASS_DIAGNOSTIC_ONLY |
| Development | 200/200 workflow | 1.106Qwen/cap6.400 | PASS_DIAGNOSTIC_ONLY |
| Saved judge | 360/360 PRE/POST stages | 83DeepSeek/cap720 | COMPLETE, provisional |

117unique judge inputs; exact-prompt dedupe và NO_ANSWER không phát sinh call
giải thích số call ít hơn stages. Không retry cả case/resume/reset/carry/fatal
hoặc NOT_RUN. 55workflow ERROR nằm trong mẫu số, không phải slot chưa chạy.
Tất cả1.106Qwen và83DeepSeek attempts nhận response; output/domain/source
contract failures không phải mất kết nối API. Revision model dịch vụ UNKNOWN;
temperature0 không bảo đảm tuyệt đối xác định.

## Kết quả chính

50câu development đã exposed nhiều lần:45grounded/5behavior, không held-out.
Strict=Citation AND Reasoning AND Conclusion theo judge hiện hành.
**Điểm provisional, không phải tỷ lệ đúng pháp lý đã được con người xác nhận.**

| Phương pháp | Raw Recall@5 | Raw MRR@5 | Raw context coverage | Strict PRE /45 | Strict POST /45 | ERROR /50 |
|---|---:|---:|---:|---:|---:|---:|
| N — Native Hybrid | 90,37% | 91,85% | 97,78% | 24 | 20 | 15 |
| H — Hybrid nội bộ | 89,63% | 88,70% | 96,30% | 23 | 21 | 7 |
| T — Hierarchy | 86,67% | 77,04% | 100% | 22 | 16 | 18 |
| A — Adaptive | 86,67% | 84,26% | 100% | 23 | 20 | 15 |

Raw là selected context trước gate; coverage là trung bình requirement-group
recall theo annotation, không chứng minh đủ mọi điều kiện/ngoại lệ pháp lý.
Đủ toàn bộ groups ở N43/45,H43/45,T45/45,A45/45; không mất raw snapshot.
Trong số đó lần lượt21/22/26/23workflow vẫn không trả ANSWER.

Gated Recall@5 secondary: N54,07%,H51,85%,T51,11%,A51,11%. Đây còn chịu tác
động clarification/release gates, không là retriever score thuần. Không đổi
định nghĩa/điểm gated của hồ sơ lịch sử.

### Paired uncertainty đã khóa trước điểm

45paired families; bootstrap10.000,seed20261010. Đơn vị là điểm phần trăm.
CI99,1667% điều chỉnh cho sáu primary contrasts, không chọn theo kết quả.

| Contrast | Delta | CI95% | CI99,1667% |
|---|---:|---|---|
| Raw Recall A−N | −3,70 | [−12,96;4,81] | [−16,30;7,41] |
| Raw Recall A−H | −2,96 | [−10,74;4,44] | [−13,46;7,41] |
| Raw Recall A−T | 0,00 | [−2,22;2,22] | [−2,96;2,96] |
| Strict POST A−N | 0,00 | [−8,89;8,89] | [−11,11;11,11] |
| Strict POST A−H | −2,22 | [−11,11;4,44] | [−13,33;8,89] |
| Strict POST A−T | 8,89 | [2,22;17,78] | [0,00;22,22] |

Cả sáu CI điều chỉnh chứa0: chưa có superiority theo primary analysis.
Không đồng nghĩa equivalence/non-inferiority; chưa khóa margin để kết luận đó.

## Phân rã đóng góp

- **Retrieval có ích nhưng chưa chuyển thành đáp án:** T/A có coverage tốt
  hơn nhưng raw Recall@5 thấp hơn Hybrid. Đây không phải phép cô lập graph cũ–
  mới hoặc riêngPPR; không quy mọi chênh lệch cho graph/embedding.
- **Shared pipeline là bottleneck lớn:**54/55ERROR ở `clarification_grounding`,
  1ở generation;73/180grounded không draft. Trace ghi126output attempts
  `INVALID_SCHEMA`, có cả domain/source constraints. Public wrapper có mã
  `INVALID_JSON` không chứng minh mọi response sai cú pháp JSON. Không bỏ
  source checks chỉ để giảm lỗi.
- **H/T bổ sung ít theo judge:** cả hai đúng15,H-only6,T-only1,both-wrong23.
  Oracle hậu nghiệm22/45 so A20/45; A bỏ lỡ2cơ hội ở pilot-073/078 (chọnT
  khi H đạt). Không là causal router labels, runtime policy hoặc gain bảo đảm.
  Targeted review còn phát hiện T-only duy nhất thiếu ý bắt buộc; chưa có
  lợi thế T-only được source review xác nhận trong lượt này.
- **Verifier có cả chặn nhầm/lọt sai:**15PRE-pass→POST-fail,0chiều ngược theo
  judge. Không gọi cả15 là đáp án đúng bị chặn: blind review cho thấy
  pilot-012/068 PRE đã sai/thiếu. Targeted pilot-146 H lại có draft đúng câu
  hỏi hẹp nhưng bị yêu cầu bao phủ Điều43(2014) chung, sau repair vẫn abstain.

| Nhóm grounded | N | H | T | A |
|---|---:|---:|---:|---:|
| DIRECT /13 | 10 | 11 | 8 | 11 |
| SYNTHESIS_COMPARISON /10 | 7 | 5 | 4 | 5 |
| SCENARIO_CALCULATION /22 | 3 | 5 | 4 | 4 |

Không chỉ vì sample ít câu khó:22/45là tình huống/tính toán và cả bốn cùng thấp.
CaseType không là nhãn router tối ưu. Behavior type agreement N2/5,H2/5,T3/5,
A1/5 chỉ là đúng loại response, không là semantic correctness.

## Source audit và giới hạn judge

24cặp metadata-selected,6/method,trên21case IDs; không24câu độc lập. Primary
trực tiếp rà question/reference/claims, selected sources, Tree canonical-linked,
PRE/POST. Nhận định và hash khóa trước khi đọc điểm judge/method bindings;
24/24packet hashes khớp settled outputs. Chỉ mù tên method, không double-blind;
cấu trúc nguồn có thể lộ phương pháp, nhiều câu đã exposed. AI audit không
human/legal certification hoặc rà trực quan lại toàn bộPDF. Không sửa gold/scores.

- 22grounded pairs:5source-correct,17không đạt;2behavior rà riêng.
- Trong9actualANSWER được judge chấm:5đúng theo audit,4không đạt;judge cho
  nhầm StrictPASS3ca: blind-006/pilot-158 N (thiếu nhánh thẩm quyền/miscitation),
  blind-010/pilot-060 N (lẫn2014/2022), blind-024/pilot-067 N (thiếu phạm vi
  bắt buộc). Đáp án sai còn lại được judge chặn đúng.
- 13NO_ANSWER tự nhận0. Agreement19/22 bị chi phối NO_ANSWER, không được gọi
  judge semantic accuracy/qualificationPASS. Không ngoại suy falsePASS3/9
  thành tỷ lệ toàn tập hoặc provider bias.
- pilot-263 A hỏi ngành dù2010Điều43(4)(b) và30SV đã đủ;pilot-016 A hỏi kỳ
  chính/phụ dù câu ghi kỳ chính: unnecessary clarification, không thiếu nguồn.
- pilot-256 có scope caveat về trường thứ hai thuộc/ngoàiĐHQGHN; phân biệt
  2010Điều32(1)/(2), không tự relabel/drop gold theo audit.

Targeted review sau unblind, không gộp randomrate:
T và A ở pilot-060 được judgePASS nhưng bỏ địa điểm tổ chức trong requiredClaim3,
dù2022Điều7(2) có trong sources. pilot-146 H draft trích đúng2014Điều24(6)/
2022Điều26(7); gate báo UNCOVERED_RELEVANT_EVIDENCE:E8 (2014Điều43 chung),
không phải thiếu hai khoản được hỏi. pilot-094 A có kết luận không cộng thưởng
đúng2022Điều32(1), nhưng thiếu phân loại/citation GPA3,58 theoĐiều47(5)(b);
không coi PRE-pass đó là đáp án hoàn chỉnh hoặc mọi uncovered gate đều sai.

## Toàn vẹn và tái lập

- Public validate_branch_protocol/run/judge PASS:405inputs, nguồn/profile/order/
  reservations/seals,counters,360saved inputs exact, parser/citation/source replay.
- 1.106Qwen START=FINISH,model qwen3-5-4b,reasoning0,max15calls/workflow<32;
  raw text max35.999bytes.83judge responses,0EVALUATION_FAILED/NOT_RUN.
- Snapshot321files khớp byte;47protected/historical hashes nguyên.
- Pre-live:16new/129focusedPASS,root3.016PASS/1existingStarlettewarning;
  Ruff/mypy265/BookRAGPASS; wrong-experiment mutation bị test bắt.
- Postrun49testsPASS/2,21s với explicit freshbasetemp. Lần trước thiếu override
  bịWindowsACL ởdefault `.pytest_tmp`:20PASS/29setupERROR, không assertionfail.
  Không sửa code/test/ACL hoặc xóa cache; receipt giữ cả commands và lỗi.
- Worktree còn nhiều thay đổi/untracked từ trước; không stage/commit/push.
  Snapshot/freeze hỗ trợ tái lập khi Git chưa chứa hết module;tmp bị ignore,
  không tự có trên checkout khác.

FreezeSHA256 `12fc1c241fb75a8f2f828360c69db8653eac9f7c9eeca726512bff156d230668`.
SummarySHA256 `75ba254f0460e3cb0fee74e4f7098435eddf05c8834ab1866dcce498fd0ca537`.
AuditSHA256 `a317fcae51ca098584b0eac896aa3e133928b0880dcec943fc48d10278d2fdfa`.
Artifacts [tmp/t132c](../../tmp/t132c/): freeze/source snapshot,smoke,
development contexts/drafts/trace/attempts,judge/seals,blind packets/decisions/seal,
summary và supplementary `postrun-verification-20261015.json`.
Supplementary không sửa records/scores/freeze đã khóa.

## Disposition và NEXT duy nhất

Đóng T132C measurement, **không đóng quality/superiority/T116/final**.
Giữ T128/AITeamVN,Hybrid+Hierarchy+router/defaultLEGACY;ANSWER_LED_V1 vẫnOFF.
Không router/ranking/graph/prompt sweep theo50câu này. N/H/T/A không thay final
B1Dense/B2Hybrid/B3Graph/Ours.

**PROPOSED/chờ user:** kiểm nguyên cơ chế ANSWER_LED_V1 đã đặc tả, không phát
minh thêm profile. Dependency là harden kênh audit/file-output binding đã khiến
T130C dừng, không sửa prompt theo hai output cũ. Sau regression cần chốt
protocol/controls/safety/budget/freeze mới; không resume/carry T130C.
Kiểm công bằng với baseline bằng source-reviewed outcomes, giữ citation/
arithmetic safety. Chỉ tăng judge score hoặc giảmERROR không đủ promote.
Không đạt thì đóng hướng đó thay vì nối chuỗi vá. Chưa triển khai/gọi thêmAPI.
