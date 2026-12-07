# Ba lần chạy test-v2 trên bản đóng băng `freeze-20261120`

Từ ngày 03/12/2026, khóa luận dùng **trung bình 3 lần chạy** dưới đây cho ba hệ thống AdaptiveRAG, HybridRAG và
HierarchicalRAG, thay cho riêng lần 2.

- **Bộ test:** `data/benchmarks/test-v2-200.json`, 200 câu, test-v2 r3, sha `c93dfdc4…`.
- **Hệ thống:** tag `freeze-20261120`, cùng cấu hình ở cả ba lần.
- **Chấm:** LLM judge `deepseek-flash` (REQUIRED_CLAIMS_V1), 0 lỗi judge ở cả 9 lượt chấm.
- **Chi tiết từng lần:** [lần 1](lan-1/README.md), [lần 2](../README.md) (chính là thư mục `final_result`, không chép
  lại), [lần 3](lan-3/README.md).
- Recall và allFound tính trên 178 câu có căn cứ.

## Từng lần

| Hệ thống | Overall L1 | Overall L2 | Overall L3 | Recall L1 | Recall L2 | Recall L3 | Call/câu L1 | Call/câu L2 | Call/câu L3 |
|---|---|---|---|---|---|---|---|---|---|
| AdaptiveRAG | 0,857 | 0,863 | 0,845 | 0,903 | 0,890 | 0,877 | 7,75 | 7,66 | 7,55 |
| HybridRAG | 0,815 | 0,802 | 0,800 | 0,828 | 0,828 | 0,828 | 5,12 | 5,24 | 5,20 |
| HierarchicalRAG | 0,865 | 0,868 | 0,868 | 0,889 | 0,892 | 0,922 | 12,47 | 12,44 | 12,48 |

Router của AdaptiveRAG chọn nhánh Hierarchical cho 75, 69 và 70 câu ở lần 1, 2, 3; các câu còn lại đi nhánh Hybrid.

## Trung bình 3 lần

| Hệ thống | Overall | Citation | Reasoning | Conclusion | Strict | Recall | allFound | Call/câu |
|---|---|---|---|---|---|---|---|---|
| **AdaptiveRAG** | **0,855** | 0,877 | 0,857 | 0,832 | 0,823 | 0,890 | 157,3/178 | 7,65 |
| HybridRAG | 0,806 | 0,832 | 0,802 | 0,783 | 0,770 | 0,828 | 146,0/178 | 5,18 |
| HierarchicalRAG | 0,867 | 0,885 | 0,872 | 0,845 | 0,837 | 0,901 | 158,3/178 | 12,46 |

## So cặp trên điểm trung bình 3 lần của từng câu

Khoảng tin cậy 95% lấy bằng cluster bootstrap (5.000 lần, seed 7).

| Cặp | Overall | Recall | allFound | Call/câu |
|---|---|---|---|---|
| AdaptiveRAG − HybridRAG | +0,049 [+0,018; +0,082] | +0,062 [+0,031; +0,095] | +0,064 [+0,032; +0,098] | +2,47 [+2,02; +2,91] |
| AdaptiveRAG − HierarchicalRAG | −0,012 [−0,036; +0,010] | −0,011 [−0,041; +0,017] | −0,006 [−0,037; +0,024] | −4,81 [−5,31; −4,33] |
| HierarchicalRAG − HybridRAG | +0,062 [+0,026; +0,097] | +0,073 [+0,031; +0,119] | +0,069 [+0,026; +0,115] | +7,28 [+7,10; +7,45] |

## Overall theo topology (trung bình 3 lần)

| Topology | n | AdaptiveRAG | HybridRAG | HierarchicalRAG |
|---|---|---|---|---|
| A0 | 22 | 0,818 | 0,818 | 0,848 |
| A1 | 53 | 0,964 | 0,943 | 0,956 |
| A2 | 22 | 0,944 | 0,763 | 0,929 |
| A3 | 21 | 0,921 | 0,915 | 0,963 |
| A4 | 12 | 0,778 | 0,500 | 0,806 |
| A5 | 44 | 0,606 | 0,573 | 0,652 |
| A6 | 26 | 0,991 | 0,996 | 0,966 |

## Cách chạy

- **Lần 1:** 3 hệ thống chạy song song, mỗi hệ thống 3 câu một lúc, và bị lỗi phía nhà cung cấp Qwen. Các câu lỗi, các
  câu chưa chạy tới và câu cùng cặp (HybridRAG 15, AdaptiveRAG 52, HierarchicalRAG 96) được chạy lại rồi ghép bằng
  `merge-runs`.
- **Lần 2:** không phải chạy lại câu nào. HierarchicalRAG có 1 câu `PROVIDER_OUTPUT_ERROR` (test-300), giữ nguyên và
  tính 0 điểm.
- **Lần 3:** AdaptiveRAG có 1 câu `PROVIDER_RATE_LIMIT` (test-010) lúc khởi động. Câu này được chạy bù rồi ghép bằng
  `merge-runs`.

## File

| File | Nội dung |
|---|---|
| `trung-binh-3-lan.txt` | Bản in gốc của các số liệu ở trên, sinh bằng `D:/KLTN/test-v2-final-20261120/scripts/final_report_avg3.py` |
| `lan-1/`, `lan-3/` | Cùng cấu trúc với thư mục `final_result` của lần 2: `dap-an-va-diem.csv`, `so-sanh-overall.csv` và thư mục `<hệ thống>/` gồm `records.jsonl`, `case-scores.jsonl`, `report.md`, `report.json`, `run-manifest.json` |

Trong `lan-1/` và `lan-3/`, thư mục `<hệ thống>` mang tên `AdaptiveRAG`, `HybridRAG`, `HierarchicalRAG` (bản gốc trong
`D:/KLTN/test-v2-final-20261120/` là `adaptive`, `forced_hybrid`, `forced_hierarchical`); nội dung file giữ nguyên
từng byte. Toàn bộ run, điểm, log và hash gốc nằm ở `D:/KLTN/test-v2-final-20261120/`.
