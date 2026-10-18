# T109E — Bảo toàn nguồn được scan đề cử khi còn ngân sách context

Ngày11/10/2026. Theo [ADR-0070](../decisions/0070-backfill-source-nominations-with-unused-budget.md),
tiếp tục T109C3-B sau diagnostic thinking T109D. Trạng thái hiện tại:
**MEASUREMENT_COMPLETE_WITH_SEMANTIC_DEFECTS; READINESS_FAIL; NOT_PROMOTED**.

## Lỗi và bản sửa

Scan đã đề cử các điều khoản nhưng consolidation chia quota đều cho từng quy
chế có thể bỏ nguồn, trong khi context tổng vẫn còn chỗ. Bản sửa không đổi
retrieval/ranking, không đưa IDs hoặc đáp án benchmark vào selector.

`SourceSelector(..., backfill_nominations=True)` giữ nguyên nguồn đã chọn và
dùng phần ngân sách tổng còn dư cho **whole Evidence đã được scan đề cử**.
Xét nguồn nhỏ trước theo UTF-8 bytes, bằng kích thước thì theo nomination order;
append nguồn được nhận theo nomination order. Không cắt/sửa text hoặc provenance,
không tăng budget, không thêm call LLM. Guard yêu cầu bounded server-owned scan
và preservation policy. Default False; chỉ development source-review runtime bật.

Đây là heuristic giữ được nhiều nguyên nguồn, không là semantic rerank. Nguồn
dài quan trọng vẫn có thể bị bỏ; scan/consolidation của model vẫn có thể chọn
sai hoặc bỏ nguồn. Vì vậy giữ nguồn không tự chứng minh answerability/completeness.
Context dài hơn cũng có thể tăng tokens/thời gian generation và verification.

## Kiểm tra offline

- Independent synthetic RED:15FAIL/1PASS trước production, do thiếu keyword;
  default legacy control PASS.16fixtures không dùng nội dung/IDs benchmark.
- GREEN focused59PASS/2,00s gồm selector, preservation, integration cả Hybrid/
  Hierarchy và pending clarification boundary. Test metadata/identity, UTF-8,
  quota, tie/order, batch sau, no-nominee, wrong scope, invalid quota và default OFF.
- Mutation tắt backfill trong process:8FAIL/8PASS, sau restore16PASS/1,65s.
  Không viết lại production file để mutation; không dùng checkout/reset.
- Root1765PASS/1warning trong115,00s. Warning là Starlette TestClient deprecation.
- Ruff packages/rag_engine và packages/eval_harness PASS; mypy Python3.12 trên
  rag_engine/eval_harness/query_api:186source files PASS. Không suppress/skip test.

### Exact saved-selection replay

Replay14lượt planner đã lưu của v6 pilot-008 qua **public SourceSelector**;
assert input candidates/text/quota/document/question giống nguyên payload đã
lưu. Canonical SourceResolver xác nhận từng article text; không search/embedding/
LLM lại, không suy score retrieval đã mất. Evidence score0 chỉ là diagnostic.

| Cùng pool/model selections, budget36000bytes | Selected sources | UTF-8 bytes |
|---|---:|---:|
| Legacy quota/preservation | 6 | 20847 |
| Backfill remainder | 9 | 30391 |

Giữ thêm Điều47/2010, Điều38/2022 và **Điều5/2022** từng được scan đề cử rồi bị
consolidation loại. Điều28/2010 vẫn không vừa phần dư; không gọi đó là hoàn chỉnh.
Cả hai lượt replay14calls **giả lập**, không network. Hybrid final byte packing
giữ toàn bộ sources/identity đã fit, có thể đổi thứ tự round-robin; integration
Hierarchy cũng giữ backfilled source. Đây không là metric retrieval/answer mới.

Artifact `tmp/t109e-source-replay-20261011-v1.json`, SHA256
`da47c90b5259f5fcd0cbcb7522f2dc3b94a4c82d35d1f8ddb5983d4f92cbe374`.

## Live confirmation

Freeze `tmp/t109e-live-input-20261011-v1.json` trước inference: cùng7controls
đã có, một case/version, serial, cap40/case, không forced route/reference answer,
thinking OFF, temperature0, không retry toàn case. Stop provider failure; ghi
summary kể cả failure và giữ remaining NOT_RUN. Source/profile/config/script
được hash pin; không gọi DeepSeek judge/Modal/finetune/ACD.

Đã chạy đủ7controls:119inference attempts,551247total tokens,338,013s tổng
thời gian workflow. Không provider failure hoặc NOT_RUN; cap lớn nhất30/40.
Request thinking OFF; usage receipt ghi reasoningTokens0. Đây không là benchmark
latency/accuracy, không có pinned price để quy đổi tiền. Mọi model inputs/outputs,
draft, verdict và failures ngữ nghĩa được giữ, không chọn lại output tốt nhất.

| Ca | Nhánh | Response | Calls | Tokens | Giây |
|---|---|---|---:|---:|---:|
| pilot-008 | Hybrid | ABSTENTION | 30 | 171034 | 99,126 |
| general-improvement-lookup | Hybrid | ABSTENTION | 27 | 204185 | 83,193 |
| pilot-017 | Hierarchy | ABSTENTION | 16 | 38953 | 28,398 |
| pilot-019 | Hierarchy | ABSTENTION | 23 | 72220 | 70,607 |
| scenario-exact-five-percent | Hierarchy | ABSTENTION | 17 | 39946 | 40,033 |
| personal-missing-applicability | Hierarchy | CLARIFICATION | 4 | 22561 | 14,516 |
| offscope-control | General | GENERAL_ANSWER/refusal | 2 | 2348 | 2,140 |

### Đối chiếu nguồn và gate, không dùng model verdict làm gold

Đọc raw drafts/verdicts và các node quy chế trong Clean Tree đã khóa bằng
SourceResolver. Đây là agent source review trên nguồn đã có; không thay thế
phê duyệt pháp lý của người biên soạn hoặc một lần rà toàn PDF mới.

- **pilot-008:** context9sources/30391bytes, có Điều5(2)(g)/2022 từng bị rơi.
  Draft vẫn nói2014 **và2022** bổ sung ngoại ngữ vào nhóm không tính GPA, trong
  khi Điều5(2)(g)/2022 chỉ liệt kê thể chất, quốc phòng và kỹ năng bổ trợ.
  Verifier chặn claim so sánh; các claim khác có supported=true nhưng flags
  applicable/granular=false. Final ABSTENTION, chưa đáp ứng câu có thể trả lời.
- **Lookup học cải thiện:** context10sources/32343bytes, dẫn đúng Điều28(5)/2010,
  Điều20(5)/2014 và Điều21(5)/2022. Initial draft đúng: D trở lên/2010, D hoặc
  D+/2014–2022. Verifier lại đọc2010 thành “chỉ D”, gửi phản biện sai vào repair;
  repair từng đổi thành “D, không bao gồm D+”, rồi sửa trở lại nhưng vẫn bị chặn.
  Đây là **verifier false-rejection/repair regression**, không thiếu căn cứ.
- **pilot-017:** context có Điều47(5) và47(7)/2022, nhưng draft vẫn kết luận Xuất
  sắc và bỏ ngoại lệ học lại:7/120≈5,83%>5%. Local review nói học lại không ảnh
  hưởng hạng, dù final gate FAIL bởi applicability/granularity. Holistic audit
  toàn evidence bị bỏ qua khi local semantic flags FAIL; feedback không chỉ ra
  ngoại lệ quyết định. Không gọi đó là final verifier falsePASS hoặc answer đúng.
- **Đúng5%:** Điều47(5)/2022 **có trong SCAN input** nhưng model không đề cử nó;
  chỉ đề cử47(7) và heading47. Backfill không thể bổ sung nguồn chưa nominated.
  Selected5sources/3749bytes không đủ căn cứ hạng đầu vào; draft gọi hạng Giỏi,
  repair còn dùng bảng điểm học phần Điều41(2)(a) thay căn cứ hạng tốt nghiệp.
  Đồng thời local review chặn suy luận6/120=5% không vượt ngưỡng bằng cách đòi
  nguồn nói sẵn kết luận, thay vì áp dụng dữ kiện không kỷ luật đã cho. Tách
  **scan miss**, **wrong-property citation** và **application-review defect**.
- **pilot-019:** pending hỏi PROGRAM, grounded review gỡ thành required=false,
  answerableConditionally=false khi context vẫn chưa rõ quy chế/năm học/tiêu chí.
  Draft đi vào trả lời theo nhiều bản thay vì hỏi dữ kiện quyết định; sau repairs
  vẫn ABSTENTION. Chưa đạt clarification control, không gọi source focus là lỗi
  boundary vì focus đã chạy sau grounded decision theo đúng contract hiện tại.
- **Personal missing applicability:** dừng CLARIFICATION trước focus/generation.
  Tuy nhiên chỉ hỏi học kỳ; chưa hỏi đủ khóa/quy chế, năm học và tiêu chí đơn vị.
  Private reasoning còn coi1,40 nằm dưới ngưỡng1,40. Vì vậy **boundary PASS**
  không đồng nghĩa missing-information reasoning hoặc toàn control PASS.
- **Ngoài phạm vi:** từ chối thời tiết, nêu rõ chỉ hỗ trợ3quy chế; không legal
  retrieval/citation hoặc generation answer ngoài miền. Control này đúng ý định.

Không tính5ABSTENTION/1CLARIFICATION/1refusal thành điểm pháp lý của benchmark.
Không chạy judge hay baseline comparison; không kết luận nguồn nhiều hơn làm
answer tốt hơn. Lượt này xác nhận source retention fix hẹp, đồng thời tiếp tục
xác nhận scan/application/clarification/verifier blockers.

Input SHA256 `bf3b3c5e7af73dc6e53ae1a911b5d1ef801c4eb9deea684d76e29b015e13cb83`.
Live summary `tmp/t109e-live-summary-20261011-v1.json`, SHA256
`2a1c794e81e6ed6ba143879fc305b9ee060640d079a51450278cf964e305b8c4`.
Integrity/source audit `tmp/t109e-source-audit-20261011-v1.json`, SHA256
`d41deb7c75c871c613fba15f0ad9b910f843e5889467ac5382ab36301d5f3350`.
Runner hash pins/source/config/gold/T109B giữ nguyên qua live và final audit.

## Ranh giới và việc tiếp

Không đổi generator/verifier/prompt/scorer/gold trong lát T109E. Rule/application
review, ngưỡng/ngoại lệ, claim/global flags của T109D vẫn là blockers cần kiểm
riêng. Chưa đóng T109/C1, chưa mở T116/T117 hoặc promote vào web/comparison.
Không chứng minh Adaptive vượt baseline từ diagnostic source retention này.

Ưu tiên tiếp T109C3-C: kiểm ranh giới claim-only review và holistic evidence
audit, lý do cho verdict/flags và feedback dùng trong repair; dùng saved positive/
negative controls với context cố định trước full workflow mới. Không ép supported
thành true, không bỏ verifier hoặc dùng citation presence thay entailment. Cùng
answer-policy phải áp dụng mọi baseline nếu được promote. T109C3-B vẫn mở ở
scan nomination miss; không thêm gold IDs/rule cho riêng khoản47 hay điểm D.

Giữ gold300 SHA256 `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`
và T109B summary SHA256 `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.
Không sửa corpus/Tree/Graph/Mapping/index, không đọc/in/sửa `.env` bằng agent;
runner chỉ privately consume credentials đã cấu hình. Không commit/push/dọn
thay đổi không thuộc lát này.
