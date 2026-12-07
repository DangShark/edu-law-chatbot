# Lần chạy 3: test-v2 200 câu, hệ thống đóng băng `freeze-20261120`

- **Bộ test:** `data/benchmarks/test-v2-200.json` (test-v2 r3, sha `c93dfdc4774d6251…`).
- **Code:** `553e2eda32f328396aaaeb46f8a00edbcdff1d93`.
- **Chấm:** LLM judge `deepseek-flash` (ADR-0119, REQUIRED_CLAIMS_V1).
- **Nguồn:** `D:/KLTN/test-v2-final-20261120/` (`runs/<hệ thống>-r3`, `scores/<hệ thống>-r3`).

Lượt 3, cũng là lượt cuối, trên cùng bản freeze: 3 hệ thống chạy song song, mỗi hệ thống 2 câu một lúc. Adaptive có 1 câu `PROVIDER_RATE_LIMIT` (test-010) ngay lúc khởi động. Theo yêu cầu của user, câu này được chạy bù riêng rồi ghép với 199 câu còn lại bằng `cli merge-runs` (`runs/adaptive-r3-final`). Ép Hybrid và ép Hier không có lỗi.

## Điểm trung bình 200 câu

Recall và allFound tính trên 178 câu có căn cứ.

| Hệ thống | Overall | Citation | Reasoning | Conclusion | Strict | Recall | allFound | Call/câu | Loại phản hồi |
|---|---|---|---|---|---|---|---|---|---|
| Adaptive | 0.845 | 0.855 | 0.850 | 0.830 | 0.820 | 0.877 | 155/178 | 7.55 | {'ABSTENTION': 24, 'ANSWER': 176} |
| Ép Hybrid | 0.800 | 0.815 | 0.800 | 0.785 | 0.765 | 0.828 | 146/178 | 5.20 | {'ABSTENTION': 29, 'ANSWER': 171} |
| Ép Hierarchical | 0.868 | 0.890 | 0.870 | 0.845 | 0.840 | 0.922 | 162/178 | 12.48 | {'ABSTENTION': 22, 'ANSWER': 178} |

Router của Adaptive chọn: {'HIERARCHICAL_RAG': 70, 'HYBRID_RAG': 130}.

## File

| File | Nội dung |
|---|---|
| `dap-an-va-diem.csv` | Mỗi dòng là một câu × một hệ thống: câu hỏi, đáp án tham chiếu, câu trả lời, trích dẫn, điểm từng tiêu chí, recall bằng chứng, số call LLM (UTF-8, mở được bằng Excel) |
| `so-sanh-overall.csv` | Mỗi câu một dòng, Overall của ba hệ thống cạnh nhau, kèm nhánh router Adaptive đã chọn |
| `<hệ thống>/records.jsonl` | Câu trả lời gốc, kèm ngữ cảnh đưa vào và trích dẫn |
| `<hệ thống>/case-scores.jsonl` | Điểm chi tiết từng câu của judge |
| `<hệ thống>/report.md`, `report.json` | Báo cáo của bộ chấm, theo topology |
| `<hệ thống>/run-manifest.json` | Thông tin run: commit, dataset, cấu hình |
