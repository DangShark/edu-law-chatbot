# Kết quả cuối cùng (final result) của khóa luận

Ba hệ thống AdaptiveRAG, HybridRAG và HierarchicalRAG được chạy trên bộ test test-v2, gồm 200 câu, rồi chấm bằng LLM
judge. Các file ở gốc thư mục này là **lần chạy thứ 2**; từ ngày 03/12/2026, khóa luận dùng **trung bình 3 lần chạy**
(mục dưới và [`ba-lan-chay/`](ba-lan-chay/README.md)).

## Số liệu dùng trong khóa luận: trung bình 3 lần

| Hệ thống | Overall | Citation | Reasoning | Conclusion | Strict | Recall | allFound | Call/câu |
|---|---|---|---|---|---|---|---|---|
| **AdaptiveRAG** | **0,855** | 0,877 | 0,857 | 0,832 | 0,823 | 0,890 | 157,3/178 | 7,65 |
| HybridRAG | 0,806 | 0,832 | 0,802 | 0,783 | 0,770 | 0,828 | 146,0/178 | 5,18 |
| HierarchicalRAG | 0,867 | 0,885 | 0,872 | 0,845 | 0,837 | 0,901 | 158,3/178 | 12,46 |

So cặp trên điểm trung bình 3 lần của từng câu, khoảng tin cậy 95% bằng cluster bootstrap (5.000 lần, seed 7):
AdaptiveRAG − HybridRAG +0,049 [+0,018; +0,082]; AdaptiveRAG − HierarchicalRAG −0,012 [−0,036; +0,010];
HierarchicalRAG − HybridRAG +0,062 [+0,026; +0,097]. Chi tiết từng lần, theo topology và cách chạy:
[`ba-lan-chay/README.md`](ba-lan-chay/README.md).

Các mục dưới đây (bảng, so cặp, đánh giá router, topology, baseline, chi phí) là số liệu của **lần 2**.

## Lần 2: thông tin lượt chạy

- **AdaptiveRAG:** hệ thống đầy đủ; router chọn nhánh Hybrid hoặc Hierarchical cho từng câu.
- **HybridRAG:** luôn đi nhánh Hybrid (dense + BM25 + RRF).
- **HierarchicalRAG:** luôn đi nhánh Hierarchical (Tree + Legal Rule Graph + Link).
- **Bộ test:** [`data/benchmarks/test-v2-200.json`](../data/benchmarks/test-v2-200.json), test-v2 r3,
  sha256 `c93dfdc4774d625181f1e1a1bf6c118d74f71d03edda2b55d2aca5dc26673929`,
  cam kết [`test-v2.commitment.json`](../data/benchmarks/test-v2.commitment.json).
- **Hệ thống:** bản đóng băng `freeze-20261120`. Code chạy ở commit `ddab38f`; phần code hệ thống giống hệt bản
  đóng băng.
- **Tên trong code:** sau lượt chạy, nhánh Hierarchical được đổi tên trong code và dữ liệu từ `bookrag` thành
  `hierarchical_rag` (chỉ đổi tên). Tag `freeze-20261120` vẫn dùng tên cũ.
- **Mô hình trả lời:** `qwen3-5-4b`, ngữ cảnh tối đa 6 KB.
- **Chấm:** LLM judge `deepseek-flash` (ADR-0119, REQUIRED_CLAIMS_V1), không có lỗi judge.
- **Câu lỗi:** không phải chạy lại câu nào. HierarchicalRAG có 1 câu `PROVIDER_OUTPUT_ERROR` (test-300: Qwen trả về sai
  định dạng); câu này được giữ nguyên và tính 0 điểm.
- **Recall và allFound:** tính trên 178 câu có căn cứ.

## Lần 2: bảng chính

| Hệ thống | Overall | Citation | Reasoning | Conclusion | Strict | Recall | allFound | Call/câu |
|---|---|---|---|---|---|---|---|---|
| **AdaptiveRAG** | **0,863** | 0,890 | 0,865 | 0,835 | 0,830 | 0,890 | 158/178 | 7,66 |
| HybridRAG | 0,802 | 0,830 | 0,800 | 0,775 | 0,755 | 0,828 | 146/178 | 5,24 |
| HierarchicalRAG | 0,868 | 0,880 | 0,875 | 0,850 | 0,835 | 0,892 | 157/178 | 12,44 |

Router của AdaptiveRAG chọn nhánh Hierarchical cho 69 câu và nhánh Hybrid cho 131 câu.

## So cặp

Khoảng tin cậy 95% lấy bằng cluster bootstrap (5.000 lần, seed 7).

| Cặp | Overall | Recall | allFound | Call/câu |
|---|---|---|---|---|
| AdaptiveRAG − HybridRAG | **+0,062 [+0,022; +0,102]** | **+0,063 [+0,023; +0,103]** | **+0,067 [+0,028; +0,110]** | +2,42 [+1,88; +2,93] |
| AdaptiveRAG − HierarchicalRAG | −0,005 [−0,040; +0,029] | −0,002 [−0,047; +0,040] | +0,006 [−0,041; +0,050] | **−4,78 [−5,33; −4,24]** |
| HierarchicalRAG − HybridRAG | +0,067 [+0,022; +0,111] | +0,065 [+0,014; +0,113] | | |

## Đánh giá router

Quyết định của router AdaptiveRAG được áp lên câu trả lời của HybridRAG và HierarchicalRAG:

- Overall 0,872, recall 0,888, 7,59 call/câu.
- So với HybridRAG: +0,070 [+0,035; +0,106]. So với HierarchicalRAG: +0,003 [−0,023; +0,030].
- Cận trên, nếu luôn chọn đúng nhánh tốt hơn: 0,900.

## Overall theo topology

| Topology | n | AdaptiveRAG | Đánh giá router | HybridRAG | HierarchicalRAG |
|---|---|---|---|---|---|
| A0 | 22 | 0,773 | 0,818 | 0,818 | 0,818 |
| A1 | 53 | 0,987 | 0,962 | 0,937 | 0,950 |
| A2 | 22 | 0,955 | 0,894 | 0,727 | 0,909 |
| A3 | 21 | 0,952 | 0,968 | 0,921 | 1,000 |
| A4 | 12 | 0,778 | 0,694 | 0,444 | 0,750 |
| A5 | 44 | 0,621 | 0,705 | 0,591 | 0,697 |
| A6 | 26 | 0,987 | 1,000 | 1,000 | 0,949 |

## Baseline ngoài: LightRAG và RAPTOR

Hai baseline ngoài chạy trên cùng 200 câu test-v2, được chấm bằng cùng bộ chấm và cùng LLM judge theo gold r3. Phần này
được bổ sung ngày 21/11/2026; các số của ba hệ thống ở trên giữ nguyên.

- **LightRAG** (`D:/LightRAG`, chế độ `mix`) và **RAPTOR** (`D:/raptor`, cây tóm tắt): là bản sao của repo gốc, chỉ
  thêm adapter để đọc bộ test và xuất kết quả. Commit cục bộ ghi trong `run-manifest.json`.
- **Mô hình trả lời:** `qwen3-5-4b`, giống ba hệ thống chính. Ngữ cảnh tối đa **24 KB**, theo quyết định ngày 13/11
  (F26); ba hệ thống chính dùng 6 KB (ADR-0132).
- **Đầu vào:** chỉ có câu hỏi, không có dữ kiện hay chú thích của bộ test.
- **Lượt chạy:** chạy trên test-v2 r1. Từ r1 đến r3 không câu nào đổi chữ câu hỏi (đã kiểm từng câu), nên câu trả
  lời vẫn dùng được. Mười câu chỉ sửa gold (027, 053, 102, 121, 122, 174, 193, 209, 267, 268) được chấm lại theo r3;
  điểm của chúng không đổi.
- **Câu lỗi:** mỗi hệ thống có 4 câu ERROR do lỗi output của model, giữ nguyên và tính 0 điểm. Lỗi phía API chỉ gặp ở
  LightRAG (provider timeout ở test-211, test-252, test-284); các câu này được chạy lại và thành công.
- **RAPTOR:** có 81 câu mà danh sách `evidence_ids` lệch với các nhãn `[E…]` trong câu trả lời. Các câu này được đọc
  lại từ câu trả lời đã lưu, không gọi lại model; citation lấy theo các nhãn `[E…]` có thật trong câu trả lời. Nếu
  tính 81 câu này là 0 điểm thì Overall còn 0,378.
- **Call/câu:** LightRAG cần 2 call (trích từ khóa và trả lời). RAPTOR cần 1 call trả lời; cây tóm tắt đã dựng sẵn từ
  trước.

| Hệ thống | Overall | Citation | Reasoning | Conclusion | Strict | Recall | allFound | Call/câu |
|---|---|---|---|---|---|---|---|---|
| LightRAG | 0,647 | 0,450 | 0,735 | 0,755 | 0,405 | 0,743 | 131/178 | 2,00 |
| RAPTOR | 0,592 | 0,440 | 0,660 | 0,675 | 0,410 | 0,606 | 101/178 | 1,00 |

So cặp với Overall, khoảng tin cậy 95% lấy bằng cluster bootstrap (5.000 lần, seed 7):

| Cặp | Overall | Recall | allFound |
|---|---|---|---|
| AdaptiveRAG − LightRAG | **+0,217 [+0,159; +0,274]** | **+0,148 [+0,090; +0,206]** | **+0,152 [+0,092; +0,210]** |
| AdaptiveRAG − RAPTOR | **+0,272 [+0,209; +0,333]** | **+0,285 [+0,217; +0,352]** | **+0,320 [+0,250; +0,392]** |
| HybridRAG − LightRAG | +0,155 [+0,100; +0,210] | +0,085 [+0,029; +0,142] | +0,084 [+0,028; +0,143] |
| HierarchicalRAG − LightRAG | +0,222 [+0,168; +0,275] | +0,150 [+0,084; +0,215] | +0,146 [+0,077; +0,213] |
| LightRAG − RAPTOR | +0,055 [−0,002; +0,110] | +0,137 [+0,075; +0,199] | |

| Topology | n | AdaptiveRAG | HybridRAG | HierarchicalRAG | LightRAG | RAPTOR |
|---|---|---|---|---|---|---|
| A0 | 22 | 0,773 | 0,818 | 0,818 | 0,909 | 0,818 |
| A1 | 53 | 0,987 | 0,937 | 0,950 | 0,792 | 0,843 |
| A2 | 22 | 0,955 | 0,727 | 0,909 | 0,576 | 0,621 |
| A3 | 21 | 0,952 | 0,921 | 1,000 | 0,683 | 0,603 |
| A4 | 12 | 0,778 | 0,444 | 0,750 | 0,472 | 0,361 |
| A5 | 44 | 0,621 | 0,591 | 0,697 | 0,447 | 0,265 |
| A6 | 26 | 0,987 | 1,000 | 0,949 | 0,577 | 0,513 |

## Chi phí trung bình mỗi câu

Số call và token là của mô hình trả lời `qwen3-5-4b` khi xử lý một câu hỏi: tách phạm vi, router, lập kế hoạch truy xuất,
sinh câu trả lời, kiểm chứng và sửa (nếu có). Không tính token của LLM judge, và không tính chi phí dựng chỉ mục từ
trước (cây, đồ thị, vector của hệ thống chính; đồ thị của LightRAG; cây tóm tắt của RAPTOR).

| Hệ thống | Call/câu | Token/câu | Token vào/câu | Token ra/câu |
|---|---|---|---|---|
| **AdaptiveRAG** | 7,66 | 38.056 | 32.246 | 5.809 |
| HybridRAG | 5,24 | 27.076 | 22.329 | 4.748 |
| HierarchicalRAG | 12,44 | 59.861 | 51.992 | 7.869 |
| LightRAG | 2,00 | 8.623 | 6.634 | 1.989 |
| RAPTOR | 1,00 | 7.629 | 6.241 | 1.388 |

- **Nguồn số liệu:**
  - ba hệ thống chính: trace của lượt chạy được báo cáo;
  - LightRAG, RAPTOR: usage mà provider trả về trong log từng call, lấy đúng lượt chạy đã tạo ra câu trả lời được chấm
    (khớp theo nội dung câu trả lời).
- **Câu lỗi** vẫn được tính token, vì model đã được gọi.
- **HierarchicalRAG, câu test-208:** trace của lượt được chấm không có số liệu token (provider không trả usage). Token của
  câu này lấy từ một lần chạy lại riêng ngày 22/11/2026. Lần chạy lại cũng có 11 call và cũng kết thúc bằng ABSTENTION.
  Điểm của câu không chấm lại. Trong CSV, câu này ghi `tokenSource = re-run 22/11/2026`; mọi câu khác ghi `scored run`.
- **Token/câu** = token vào + token ra.
- **Số liệu từng câu:** `chi-phi-moi-cau.csv`. Script: `D:/KLTN/test-v2-final-20261120/scripts/token_report.py`.

## File

| File | Nội dung |
|---|---|
| `dap-an-va-diem.csv` | Mỗi dòng là một câu × một hệ thống: câu hỏi, đáp án tham chiếu, câu trả lời, trích dẫn, điểm từng tiêu chí, recall bằng chứng, số call LLM (UTF-8, mở được bằng Excel) |
| `so-sanh-overall.csv` | Mỗi câu một dòng: Overall của ba hệ thống cạnh nhau và nhánh router AdaptiveRAG đã chọn |
| `<hệ thống>/records.jsonl` | Câu trả lời gốc, kèm ngữ cảnh đưa vào và trích dẫn |
| `<hệ thống>/case-scores.jsonl` | Điểm chi tiết từng câu của judge |
| `<hệ thống>/report.md`, `report.json` | Báo cáo của bộ chấm, theo topology |
| `<hệ thống>/run-manifest.json` | Thông tin run: commit, sha của dataset, cấu hình, mô hình |
| `so-lieu-goc.txt` | Bản in gốc của các số liệu ở trên |
| `dap-an-va-diem-baseline.csv` | Giống `dap-an-va-diem.csv`, cho LightRAG và RAPTOR |
| `so-sanh-overall-5-he-thong.csv` | Mỗi câu một dòng: Overall của năm hệ thống cạnh nhau |
| `so-lieu-goc-baseline.txt` | Bản in gốc của các số liệu ở mục baseline |
| `chi-phi-moi-cau.csv` | Mỗi dòng là một câu × một hệ thống: số call, token vào, token ra, tổng token, nguồn token |
| `SHA256SUMS.txt` | Hash của các file trong thư mục này |

`<hệ thống>` là một trong năm thư mục `AdaptiveRAG`, `HybridRAG`, `HierarchicalRAG`, `LightRAG`, `RAPTOR`. Trong các file
JSON/JSONL gốc, các hệ thống mang mã nội bộ `ADAPTIVE`, `FORCED_HYBRID`, `FORCED_HIERARCHICAL`, `LIGHTRAG`, `RAPTOR`.
Bộ chấm ghi điểm của hai baseline ở `D:/KLTN/test-v2-runs/scores-r3/`. Script xuất là
`D:/KLTN/test-v2-final-20261120/scripts/export_baselines.py`.
