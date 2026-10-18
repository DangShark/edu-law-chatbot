# T143 — Graph v2 nâng cấp có cấu trúc (liên kết phiên bản + khái niệm dùng chung)

Quyết định: [ADR-0100](../docs/decisions/0100-graph-v2-structured-upgrade.md).
User duyệt 17/10/2026: Graph v2 tập trung vào liên kết giữa phiên bản và khái niệm dùng
chung; làm cách 1 (nâng cấp có cấu trúc) trước, đo lại; không như kỳ vọng thì cách 2
(xây lại graph, task T144 riêng).

## Mục tiêu bàn giao

Bundle bất biến `bookrag-aiteamvn-2048-v2-aligned-20261017` có cạnh `CORRESPONDS_TO` đã rà
nguồn; BookRAG đọc và dùng cạnh này trong PPR; bảng đo dev (0 LLM) BookRAG T128 vs v2 vs
Hybrid và Adaptive mô phỏng; kết luận PASS/FAIL theo gate ADR-0100.

## Chuỗi task

| Task | Nội dung | Phụ thuộc | Verification |
|---|---|---|---|
| T143A | ADR-0100, Specification, plan/todo, task plan | — | Tài liệu đồng bộ |
| T143B | `retrieval/bookrag/version_alignment.py`: sinh ứng viên Điều/Khoản/khái niệm (hàm thuần), ledger hash-bound; CLI `bookrag-align-candidates` chỉ gọi API | A | Unit test (cặp tốt nhất hai chiều, khác văn bản, ngưỡng, tất định), ruff, mypy |
| T143C | Loader/PPR nhận `CORRESPONDS_TO` (endpoint cùng loại, khác văn bản, hai chiều) | A | Test loader chấp nhận/từ chối, bundle T128 vẫn nạp, test PPR lan qua cạnh |
| T143D | Rà nguồn mọi ứng viên → `configs/data/graph-v2-alignment-review-20261017.json` (ACCEPT/REJECT/ADD + lý do) | B | Ledger phủ đủ ứng viên, mọi ADD có lý do; số liệu rà |
| T143E | Publisher `publish_alignment_release` + CLI `bookrag-align-publish`; publish bundle mới, không kích hoạt | C, D | Test publisher (thêm cạnh, source_ids, từ chối ứng viên chưa rà/cùng văn bản, cha bất biến); `bookrag-verify` trên bundle mới; hash T128 giữ nguyên |
| T143F | Đo dev 0 LLM: BookRAG T128 vs v2 (125 câu, plan đã lưu), Hybrid T141, Adaptive mô phỏng | E | Receipt `tmp/t143/...`; gate G2/G3 |
| T143G | Nếu G2/G3 PASS: router V3 (OFF) + test; đo live dev cần provider và envelope, held-out cần user quyết định | F | Test router; receipt live |
| T143H | Báo cáo, cập nhật status/README; FAIL → lập T144 (xây lại) | F/G | Báo cáo, status |

## Quy tắc

- Chỉ dùng dev (`data/benchmarks/t140-split-v1.json`) để thiết kế/ngưỡng; không đọc
  held-out. Không đưa câu hỏi/ID benchmark vào code hay quyết định rà.
- Ngưỡng ứng viên cố định trước khi rà; rà quyết định cuối, không sửa ngưỡng theo điểm.
- Không đổi Tree, citation, family vectors, gold, scorer, model, embedding, Hybrid.
- Không kích hoạt bundle mới trong `configs/retrieval/bookrag-v1.yaml` khi chưa có quyết
  định promote của user.

## Envelope

T143A–F: 0 LLM, 0 provider call. T143G live chỉ chạy khi gate F PASS, trong envelope
retrieval dev ≤ 1.000 Qwen, ≤ 10/câu, 0 judge; held-out cần user duyệt.

## Phát hiện phụ (chưa sửa, ghi để quyết định sau)

- Scorer resolve node gold ở mức Điều thành toàn văn Điều (`aggregate_articles=True`), nên
  pilot-009 bị 0 dù hạng 1–3 đúng Điều gold. Scorer đang khóa; cần user quyết định.
- 157 entity chỉ trỏ tới family chỉ có tiêu đề Điều (53 khái niệm/phạm vi); 1.475 entity
  PROVISION có tên là đường dẫn. Để xét ở bước sau nếu G2 cho thấy seed entity là nút thắt.

## Quay về

Không đổi config mặc định; bundle T128 và profile hiện hành giữ nguyên. Xóa tham số
`BookRAGConfig` thí nghiệm là quay về.
