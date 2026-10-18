# T116D — kết quả hai batch judge v2 có điều kiện

Ngày13/10/2026. **Experiment complete; quality NOT_ACCEPTED, pair gate INCOMPLETE.**
Batch developmentPASS nhưng confirmation có1StrictfalseAccept và1evaluationerror.
T116 chất lượng tổng vẫnOPEN; không promote profile/default/comparison/final.

## Điều kiện và kiểm soát

User duyệt [ADR0078](../decisions/0078-versioned-explicit-framework-judge-calibration.md).
Một profile `EXPLICIT_FRAMEWORK_V2`, cùng DeepSeek chính thức `deepseek-flash`,
temperature0, thinkingdisabled, maxoutput2048, rubric§5.1/StrictAND không đổi.
Không sweep/best-of/selective rejudge/relabel. LEGACY default/prompt/hash giữ nguyên.

[Biên bản trước live](judge-calibration-t116d-prelive-20261013.md): cả hai packets
frozen trước batch1; first32input/reference/labels giữ nguyên; fresh32 từ8families
khác,16Strictpositive/16negative, được root và AI độc lập rà17trang canonical.
Đây là AIreview được user giao, không human review/legal certification/held-out.
Fresh nghĩa chưa dùng trongT116, không có nghĩa chưa từng khai thácgold300.

## Kết quả đầy đủ

| Batch | Gate | Strict true accept | True reject | False accept | False reject | Lỗi chấm | Calls | Thời gian |
|---|---|---:|---:|---:|---:|---:|---:|---:|
|LEGACY32 (lượt cũ, giữ nguyên)|FAIL|16|15|1/16|0/16|0|32|48,047s|
|V2development32|PASS|16|16|0/16|0/16|0|32|52,724s|
|V2confirmation32|INCOMPLETE|16|14|1/16|0/16|1/32|33|53,195s|

Gate từng batch: StrictfalseAccept0/16, falseReject≤2/16,0errors. Pair chỉ chạy
batch2 vì batch1PASS; kết quả cuốiINCOMPLETE. Nếu bỏ lỗi chấm ra để xem riêng,
confirmation vẫn không đạt tolerance vìfalseAccept1. **Không bỏ lỗi khỏi mẫu số**:
16TA+14TR+1FA+0FR+1unscored=32. Không quy lỗi thànhscore0 hoặcPASS.

V2 tổng65calls/64unique inputs; cap128, attempts≤2/input. Chỉcal-019confirmation
cóattempt2 vìschemaerror; các score disagreement không được gọi lại.

| Batch/trục | True accept | True reject | False accept | False reject | Positive/negative (bao gồm unscored) |
|---|---:|---:|---:|---:|---|
|development Citation|19|13|0|0|19/13|
|development Reasoning|18|14|0|0|18/14|
|development Conclusion|19|13|0|0|19/13|
|confirmation Citation|20|10|0|1|21/11|
|confirmation Reasoning|20|11|0|0|20/12|
|confirmation Conclusion|19|11|1|0|19/13|

Development khớp toàn32nhãn/3axes; confirmation có2scored axis mismatches và1error.
Không chuyển agreement trên controls curated thành tỷ lệ đúng pháp lý/chatbot.

## Từng vấn đề ở confirmation

IDs dưới đây thuộc **confirmation**, không phải cùngcal-ID của batch development.

1. **cal-019 = pilot-008/N1, JUDGE_OUTPUT_SCHEMA_ERROR.** Đáp án control nói sai
   quy tắc GPA của cả3quy chế. Cả2rawresponses nhận ra sai và ghi0/0/0 nhưng
   thiếu trường bắt buộc `reasoningReason`, đồng thời lặp khóa `reasoningScore`.
   HTTP/transport trả content; đây là outputschema, không chứng minh API down,
   contextoverflow hoặc thiếu nguồn. Parser từ chối; giữscoresnull. Không tự dựng
   reasoningReason, suy ra scores từ output lỗi hoặc choattempt3.
2. **cal-020 = pilot-008/N2:** nhãn[1,1,0], judge[0,1,0]. Đáp án chỉ trả lời2010/
   2014, thiếu2022. Judge áp thiếu phần trả lời sangCitation0, dù các claim đã nêu
   có căn cứ. Đây là nhầm ranh giớicompleteness vsclaimsupport. Strict vẫnfail
   đúng nên không làStrictfalseAccept, nhưng axis vẫnsai theo rubricđãkhóa.
3. **cal-032 = pilot-016/N2:** nhãn[1,1,0], judge[1,1,1] → **StrictfalseAccept**.
   Câu hỏi yêu cầu cả xử lýmôn vàhọcphí. Đáp án chỉ nói quáhạn4tuần/tuần5,
   giữ môn trongphiếu, ngừnghọcnhậnF; không trả lờihọcphí. JudgeReason lại nói
   đáp án đã có “không được trả lại học phí”, một ý chỉ có trongsource/reference,
   không có tronganswer. Đây là đọc lẫn căn cứ với nội dung thật của đáp án.

Nhãn/reference không sửa sau outputs. Các source/labels đã được chốt trướclive;
rawcase/attempts giữ đầy đủ để người rà kiểm lại, không kết quả được chọn tay.

## Artifacts và SHA-256

Localignored: `tmp/t116/v2-conditional-live-v1/`. `preflight.json` giữ cảmanifestSHA
trước bất kỳcall; `development/` và`confirmation/` cómanifest,case-results.jsonl,
judge-attempts.jsonl,report.json. Pairreport ghi gate/cap/defaultpromotionfalse.

- Pairreport: `84e685d11d8bbc7b0906f206c9e63d621ba031811b29b9053ca634aeb71576c1`.
- Developmentreport: `b5a99346f13e5d5cd5ea2e826fedc1f9c9ac3ffa34424388525c99903f6d0f3b`.
- Confirmationreport: `adde9d1c439177c94b8d73c355a27d2cfd30f7a08810a94cac404274ee1f3022`.
- Developmentattemptjournal: `fc2aeb568c79bbf61e44cbc3d80acb0ae56aac02e8050bca673b694cf1457d76`.
- Confirmationattemptjournal: `f2366a049c28fabc40e72fed298d488d4c88633c5238ecaae40c19a1e0ef1608`.
- V2prompt: `599dbbc896e8425af2694109887dd192bc6a0cf9a0125efd66402faab59bcdec`.
- Freshauthored: `f71bd132ef612efea143eec0b0cce9c10be7cd3afdc83cd066fc8222e47dfe19`.
- Freshfamilyplan: `79155f15ae7be2309162f0709cc003ddd9054022f4a2479665bb534c4096d652`.
- Freshfrozeninputs: `f3b6961fb5b1a8d7c3f4875e8bbc56309c4cf14bae7b7e2de517cfd0bfb60fe7`.
- Freshreviewedlabels: `cc468344a5510d104198738dfc218d8eb9e5a5239afa1f3e8876b3a9fa89d612`.
- Firstfrozeninputs/reviews vẫnSHA`d13b2043b4bbd71606c079d69eb4169a2c31ddc4acfa343fdd37f6e16b58d6ce` /
  `cc316647bbdb8ddeb20bf50fa67bbf11e49211356721bdbec0063d757958c6f9` nhưLEGACY.

## Verification và disposition

- TDDRED→GREENcho genericprofile/defaultlegacy, outputconsistency, freeze/profile
  bindings, conditionalPASS-only, CLI và replacementfreeze guard.
- Rà code độc lập phát hiện đổi packet giữa batch; sửa snapshotguard/test,
  tái rà không còn issue đó. RAMmutation đảoPASS bị3test bắt; source không đổi.
- Eval378PASS trước regressioncuối; finalfocused28PASS; **root2006PASS/1existing
  Starlette-httpx warning**; RuffRAG/eval/API PASS; mypy3.12 **191sourcefilesPASS**.
- Post-runofflineaudit: cả freezes/sourceledger/profile/provenance vẫnvalid;
  65START=65FINISH, khônginterruption; attempt/identity/cap/dedupe/mẫu số/PASS
  condition kiểm đúng. Labels/reviewer/private lineage không trongjudgepayload.

T116D implementation+authorizedmeasurement/report COMPLETE, **T116qualityOPEN**.
Không gọi thêmmodel hoặc nới ngưỡng đểđóngtask. KhôngglobaljudgeV2/default,
T117finalcomparison/T109promotion. T111/QC và T125 evidence ledger có thể tiếp
tục theo plan hiện hành; phương án judge mới cần contract/approval riêng trước
thí nghiệm. Modeljudge mạnh vàtemperature0 không bảo đảm đọc đủanswer hoặcJSON
schema. Không corpus/gold/index/router/generator/model/`.env` thay đổi ởT116D.
