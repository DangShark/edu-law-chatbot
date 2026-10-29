# T151 — F1 retrieval đối chiếu gold archive (23/10/2026)

Theo yêu cầu user: tính offline từ kết quả từng câu của **V4 + PLAN_SOLVE_V1 + thinking DEEP**.
Không sinh lại đáp án/truy xuất; 0 network/LLM call. Đây là metric bổ sung, không sửa scorer chính hay điểm đã khóa.

## Kết quả

| Tập câu đã chạy | Câu chấm retrieval | Precision@5 tham chiếu gold | Recall@5 theo nhóm | F1@5 tham chiếu gold (macro) |
|---|---:|---:|---:|---:|
| Tập 141 câu | 125 | 28,96% | 95,00% | **41,60%** |
| Tập 159 câu | 143 | 29,37% | 96,25% | **42,60%** |
| Toàn bộ 300 câu | 268 | 29,18% | 95,67% | **42,13%** |

32 câu cần hỏi lại/không đủ căn cứ không có nhóm evidence để chấm retrieval: N/A, không đưa vào mẫu số 268.
Câu có căn cứ mà context rỗng/lỗi vẫn nhận 0, không bị loại. Đúng 300 ID `pilot-001`–`pilot-300`, mỗi ID một dòng.

| Loại câu | Số câu | Precision@5 tham chiếu gold | Recall@5 theo nhóm | F1@5 tham chiếu gold |
|---|---:|---:|---:|---:|
| Tra cứu trực tiếp | 77 | 21,30% | 100,00% | 34,76% |
| Tổng hợp/so sánh | 60 | 52,00% | 89,25% | 64,59% |
| Tình huống/tính toán | 131 | 23,36% | 96,06% | 36,19% |

## Cách tính và giới hạn

Protocol bổ sung: `gold-reference-group-unit-f1@5-v1`.

1. Lấy context **cuối đã lưu**, bỏ unit trùng `nodeId` (giữ bản đầu), chỉ xét 5 unit đầu.
2. Dùng canonical Tree và hàm visibility hiện hành: chỉ credit node/đoạn con khi nội dung nguồn thực sự xuất hiện.
   Metadata có node ID nhưng thiếu nội dung không được credit. Không lấy citation trong đáp án làm nhãn retrieval.
3. Unit khớp gold nếu nội dung hiển thị của nó chứa ít nhất một node trong các support option của required claims.
   **P = số unit top 5 khớp gold / 5.** Thiếu vị trí cũng là miss; không đổi mẫu số thành số unit trả về.
4. **R = số nhóm căn cứ bắt buộc đã thỏa / tổng nhóm**: mỗi nhóm cần đủ một phương án `allOf` trong `anyOf`,
   giữ logic của scorer `2.2-fragment-visible-context` hiện hành.
5. **F1 từng câu = 2 × P × R / (P + R)**; P + R = 0 thì F1 = 0. Điểm bảng là trung bình F1 của từng câu (macro).

Đây là trung bình điều hòa giữa **precision theo unit** và **recall theo nhóm căn cứ**, không phải F1 tập node cổ điển:
P/R không dùng chung một biến TP/FP/FN. Đặt tên đầy đủ khi trích báo cáo; không trình bày như standard node-set F1.

Giả định đóng theo gold: đoạn không khớp gold bị tính là miss tham chiếu, **chưa được xác nhận là không liên quan**.
Gold không liệt kê hết mọi căn cứ hợp lệ nên điểm không phải precision/F1 relevance đã rà đầy đủ. Scorer chính và
trạng thái `INCOMPLETE` của nó giữ nguyên. Cách tính này cũng không đo phần trăm byte liên quan bên trong một Điều dài.

Ví dụ: một câu chỉ cần một căn cứ; trong top 5 có một unit chứa căn cứ ấy và bốn unit không khớp gold. Khi đó
R = 100%, P = 20%, F1 = 33,33%. Vì vậy Recall cao và F1 tham chiếu thấp không mâu thuẫn.
Nhóm so sánh thường cần nhiều căn cứ hơn nên có thể có precision/F1 cao hơn nhóm tra cứu; không suy ra câu so sánh dễ hơn.

Trung bình điều hòa của **P trung bình và R trung bình** toàn tập là 44,72%; đây là một phép tổng hợp khác, không thay
con số **macro F1 42,13%** đã chọn.

## Phiên bản và tái lập

- Gold: `data/benchmarks/archive/v1/gold-300-candidates-v1.json`, **360 câu**, SHA-256
  `0f00dd14210abb098370ededb26eb3c7bf34749af6a74fed33cccff00cb2e2d9`.
- T151 freeze ghi bản gold 300 câu SHA-256 `5d94e440483799413e5a94b7065a2df155aff98329642ba2b9f66c33111cd634`.
  Do đó đây là **chấm bổ sung bằng bản archive**, không khẳng định đã khôi phục đúng byte gold của lần chạy gốc.
  Chỉ join 300 ID đã chạy, không thêm 60 câu chưa có output. Question và caseType khớp cho mọi ID.
- Chấm lại từ các file `tmp/t151/{dev-v1,heldout-v1}/run/cases.jsonl`, lọc method
  `ADAPTIVE_V4_PLAN_SOLVE_V1_THINK1024`. **0/268 câu lệch Recall@5** so với điểm đã lưu; điều này không chứng minh
  mọi trường gold giữa hai phiên bản đều giống nhau.
- Tree dùng giải mã visibility: `data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json`.
- Kết quả cuối: [summary.json](../../tmp/t151/gold-reference-f1-20261023-verified/summary.json),
  [cases.csv](../../tmp/t151/gold-reference-f1-20261023-verified/cases.csv),
  [cases.jsonl](../../tmp/t151/gold-reference-f1-20261023-verified/cases.jsonl).
  Summary ghi hash input trước/sau, hash output, số câu và điểm theo nhóm. Không sửa raw T151.
- Thư mục không có hậu tố `-verified` là lượt tính đầu, bị thay thế bởi kết quả trên sau bổ sung kiểm hash đầu vào
  và sửa type; CSV/JSONL hai lượt phải trùng byte. Không dùng nó làm receipt cuối.

```powershell
uv run --locked --offline --no-sync python -m edu_law_eval.gold_reference_f1 `
  --gold data/benchmarks/archive/v1/gold-300-candidates-v1.json `
  --tree data/indexes/bookrag-aiteamvn-2048-v2-aligned-20261017/citation-tree.json `
  --run tmp/t151/dev-v1 --run tmp/t151/heldout-v1 `
  --output tmp/t151/gold-reference-f1-reproduce
```

Lệnh từ chối ghi đè output đã tồn tại. Verification: 24 test của metric/scorer/comparison đạt với basetemp riêng;
Ruff hai file và mypy module mới đạt. Vòng regression đầu lỗi quyền basetemp `.pytest_tmp` ở 4 test, đã chạy lại đủ
24 test tại `tmp/t151-f1-tests-20261023`; JUnit giữ ở `tmp/t151-f1-tests-20261023.junit.xml`.

Không chạy lại judge, không cập nhật điểm đáp án hoặc báo cáo PDF T151 trong lượt này.
