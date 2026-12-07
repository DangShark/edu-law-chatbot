# Lần chạy 1: test-v2 200 câu, hệ thống đóng băng `freeze-20261120`

- **Bộ test:** `data/benchmarks/test-v2-200.json` (test-v2 r3, sha `c93dfdc4774d6251…`).
- **Code:** `461e731f7d8c18180e0d5a4641a5bd0726485d11`.
- **Chấm:** LLM judge `deepseek-flash` (ADR-0119, REQUIRED_CLAIMS_V1).
- **Nguồn:** `D:/KLTN/test-v2-final-20261120/` (`runs/<hệ thống>-final`, `scores/<hệ thống>-final`).

Lượt đầu chạy 3 hệ thống song song, mỗi hệ thống 3 câu một lúc, và bị lỗi phía nhà cung cấp Qwen (PROVIDER_REQUEST_ERROR, RATE_LIMIT). Theo quyết định của user (20/11), các câu lỗi, các câu chưa chạy tới và câu cùng cặp được chạy lại từng hệ thống một, mỗi lần 2 câu (Hybrid 15, Adaptive 52, Hier 96), không còn câu lỗi nào. Hai phần được ghép bằng `cli merge-runs` thành đủ 200 câu.

## Điểm trung bình 200 câu

Recall và allFound tính trên 178 câu có căn cứ.

| Hệ thống | Overall | Citation | Reasoning | Conclusion | Strict | Recall | allFound | Call/câu | Loại phản hồi |
|---|---|---|---|---|---|---|---|---|---|
| Adaptive | 0.857 | 0.885 | 0.855 | 0.830 | 0.820 | 0.903 | 159/178 | 7.75 | {'ABSTENTION': 23, 'ANSWER': 177} |
| Ép Hybrid | 0.815 | 0.850 | 0.805 | 0.790 | 0.790 | 0.828 | 146/178 | 5.12 | {'ABSTENTION': 31, 'ANSWER': 169} |
| Ép Hierarchical | 0.865 | 0.885 | 0.870 | 0.840 | 0.835 | 0.889 | 156/178 | 12.47 | {'ABSTENTION': 22, 'ANSWER': 178} |

Router của Adaptive chọn: {'HIERARCHICAL_RAG': 75, 'HYBRID_RAG': 125}.

## File

| File | Nội dung |
|---|---|
| `dap-an-va-diem.csv` | Mỗi dòng là một câu × một hệ thống: câu hỏi, đáp án tham chiếu, câu trả lời, trích dẫn, điểm từng tiêu chí, recall bằng chứng, số call LLM (UTF-8, mở được bằng Excel) |
| `so-sanh-overall.csv` | Mỗi câu một dòng, Overall của ba hệ thống cạnh nhau, kèm nhánh router Adaptive đã chọn |
| `<hệ thống>/records.jsonl` | Câu trả lời gốc, kèm ngữ cảnh đưa vào và trích dẫn |
| `<hệ thống>/case-scores.jsonl` | Điểm chi tiết từng câu của judge |
| `<hệ thống>/report.md`, `report.json` | Báo cáo của bộ chấm, theo topology |
| `<hệ thống>/run-manifest.json` | Thông tin run: commit, dataset, cấu hình |
