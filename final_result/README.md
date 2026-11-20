# Kết quả cuối cùng (final result) của khóa luận

Đây là kết quả chính thức dùng trong khóa luận: ba hệ thống AdaptiveRAG, HybridRAG và HierarchicalRAG được chạy trên bộ test test-v2, gồm 200 câu, rồi chấm bằng LLM judge.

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

## Bảng chính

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
| `SHA256SUMS.txt` | Hash của các file trong thư mục này |

`<hệ thống>` là một trong ba thư mục `AdaptiveRAG`, `HybridRAG`, `HierarchicalRAG`. Trong các file JSON/JSONL gốc, ba hệ thống
mang mã nội bộ `ADAPTIVE`, `FORCED_HYBRID`, `FORCED_HIERARCHICAL`.
