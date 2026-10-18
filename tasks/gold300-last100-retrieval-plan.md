# T97 — Đo retrieval 201–300 sau sửa dữ liệu

06/10/2026. COMPLETE. Depends T95/T96. User yêu cầu ba loại RAG;
authorization live Modal đã có, dừng GPU sau khi hoàn tất kể cả lỗi.

## Acceptance và verification

- Lấy đúng 100 record vị trí 201–300 / pilot-201…pilot-300 từ gold300 v1,
  bảo toàn nội dung/ID/order, lưu input snapshot và full-source SHA-256.
- Validate schema/claim groups/source nodes trước gọi API. Không sửa nhãn,
  runtime/router/planner/budget/scorer để làm điểm đẹp hơn.
- Ba điều kiện BOOKRAG_ONLY, HYBRID_ONLY và ADAPTIVE thật qua router/guards;
  QuestionContext rỗng, gold chỉ đưa vào scorer sau retrieval. Không generation/judge.
- 87 grounded chạy public retrieval-comparison, scorer 2.2, chung budget
  36.000 UTF-8 text bytes. 13 non-grounded chạy public workflow.retrieve riêng
  cùng ba điều kiện, lưu raw result/status/routes; Recall N/A vì không có gold
  evidence groups. Không đổi denominator grounded thành 100 hoặc tự gán 0/1.
- Snapshot/hash checkpoint ở output mới `tmp/t97/retrieval-201-300-20261006/`.
  Tối đa một lượt retry service errors, không rerun ca điểm thấp.
- Report macro Recall@5/MRR@5/final-context recall/full coverage, theo hai
  segment 201–250 và 251–300, paired comparison/route/tokens/errors; precision
  incomplete nếu thiếu nhãn relevance exhaustive, không gọi retrieval là answer accuracy.
- Kiểm hash nguồn/runtime sau chạy, 261 scored + 39 non-grounded status records,
  không thiếu record/lỗi bị giấu. Receipt stop-containers phải có after=[];
  report/task/status chỉ COMPLETE khi verification đủ.

## Checkpoints

- [x] input/schema/source preflight ? 100 schema PASS, 87 grounded/13 non-grounded, 169 claim groups/134 source nodes
- [x] live grounded + non-grounded retrieval — 261 scored + 39 N/A status,
  một router timeout pilot-300 retry đúng một lần thành công, raw attempts giữ.
- [x] audit/summarize/report và dừng Modal xác nhận — source/runtime hashes
  nguyên, 261 canonical context/score reconstructions PASS, container after=[].

Full-context recall: Book/Adaptive 100%, Hybrid 98,85% (thiếu pilot-294 ở
selection dù có candidate Điều 42). Recall@5: Hybrid 95,40%, Adaptive 89,85%,
Book 89,27%. Adaptive 72 Book/15 Hybrid grounded routes; 13 non-grounded
READY ở boundary, không chấm Recall hoặc coi là answer accuracy.
[Báo cáo/verification](../docs/operations/gold300-last100-retrieval-20261006.md).
