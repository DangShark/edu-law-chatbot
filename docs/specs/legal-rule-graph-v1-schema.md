# Schema: Legal Rule Graph v1 (Graph v3) — T150

Quyết định: [ADR-0104](../decisions/0104-legal-rule-graph-v1.md). Trạng thái: **DESIGN** (18/10/2026), chưa
có code hay release. Schema version: `legal-rule-graph/1.0`.

## 1. Nguyên tắc

1. **Tree là nguồn sự thật.**
   - Mỗi record trỏ về node cây (`nodeId` trong `citation-tree.json` của bundle phục vụ hiện hành) và
     trích dẫn nguyên văn từ `normalizedText` của node đó.
   - Không chép lại văn bản dài, không diễn giải nội dung pháp lý.
2. **Không lặp lại cây.**
   - Phân cấp Điều/Khoản/Điểm lấy từ Tree.
   - Graph chỉ chứa khái niệm dùng chung, cấu trúc quy tắc, dẫn chiếu, ngoại lệ và quan hệ phiên bản.
3. **Không có hub.**
   - DOCUMENT không phải node của traversal.
   - Khái niệm có bậc quá cao, hoặc quá chung, mang cờ `STOP` và bị loại khỏi lan truyền.
4. **Mọi trường ngữ nghĩa đều có trích dẫn.**
   - `quote` phải là chuỗi con chính xác của `normalizedText`, kèm `start`/`end`.
   - Giá trị số phải xuất hiện trong `quote`.
   - Code kiểm các điều kiện này. Record không đạt bị loại, không bị chỉnh cho khớp.
5. **Xác định và truy vết.**
   - LLM chỉ điền cấu trúc cho ứng viên mà code đã sinh.
   - Ledger khóa sha256 của nguồn, prompt, output thô và quyết định.

## 2. Bố cục release

```
data/indexes/legal-rule-graph-v1-<YYYYMMDD>/
  manifest.json        # schemaVersion, releaseId, hash mọi file, hash tree/bundle cha, model, prompt hash, số đếm
  concepts.json        # ConceptVocabulary
  rules.jsonl          # một RuleCard mỗi dòng
  references.json      # ReferenceEdge[] (REFERS_TO, EXCEPTION_TO)
  alignments.json      # VersionAlignment[] (CORRESPONDS_TO)
  graph.json           # đồ thị biên dịch (node/edge) cho traversal, sinh tất định từ 4 file trên
  audit.json           # kết quả kiểm cơ học + audit mẫu, precision theo lớp
data/reports/t150-legal-rule-graph/
  candidates/          # ứng viên tất định (regex, embedding, cặp T143)
  ledger.jsonl         # mỗi call: id ứng viên, prompt sha, request/response sha, trạng thái, lỗi
  raw/                 # output thô DeepSeek (dữ liệu không tin cậy)
  review/              # audit mẫu của agent
```

Release chỉ được publish khi `audit.json` đạt ngưỡng nội tại của ADR-0104. Release bất biến; mọi sửa đổi
tạo release mới.

## 3. Đơn vị nguồn

- **Unit trích xuất** là một family của Tree: Khoản kèm các Điểm của nó, hoặc Điều không có Khoản.
  Có 726 family, khoảng 285 nghìn ký tự.
- LLM nhìn toàn family và câu dẫn của Điều cha. Mỗi trích dẫn nằm trong đúng một node.
- `statement` phải nằm trong node của rule (`provision`).
- Các trích dẫn khác có thể lấy từ thành viên family hoặc từ câu dẫn của Điều cha (`[N0]`).
  - Ví dụ: chủ thể "Sinh viên" chỉ xuất hiện ở câu dẫn Điều.
  - Quy tắc này bổ sung ngày 18/10, sau khi điểm dừng T150D phát hiện lỗi.
  - Câu dẫn không bao giờ là node của rule.
- `ProvisionRef = { "nodeId": str, "documentId": str }`. `documentId` thuộc
  {`vnu_qd_3079_2010`, `vnu_qd_5115_2014`, `vnu_qd_3626_2022`}.
- `Quote = { "nodeId": str, "text": str, "start": int, "end": int }`. Điều kiện:
  `normalizedText[start:end] == text`, và `text` không rỗng.

## 4. Concept vocabulary (`concepts.json`)

```json
{
  "schemaVersion": "legal-rule-graph/1.0",
  "concepts": [
    {
      "conceptId": "gpa_cumulative",
      "label": "điểm trung bình chung tích lũy",
      "aliases": ["GPA tích lũy", "điểm TBCTL"],
      "category": "METRIC",
      "stop": false,
      "definitionQuotes": [Quote],
      "documents": ["vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"]
    }
  ]
}
```

- `conceptId`: slug ASCII `[a-z0-9_]+`, duy nhất. Khái niệm **không** thuộc riêng một văn bản. Đây là
  điểm khác căn bản với graph cũ.
- `category` ∈ {`ACTOR` (sinh viên, giảng viên, thủ trưởng đơn vị…), `ACADEMIC_STATUS` (cảnh báo học
  vụ, thôi học, bảo lưu…), `PROCESS` (đăng ký học phần, xét tốt nghiệp, chuyển ngành…), `METRIC` (GPA,
  tín chỉ tích lũy, điểm học phần…), `COURSE_TYPE` (GDQP-AN, GDTC, học phần tự chọn…), `PROGRAM` (văn
  bằng kép, liên kết…), `DOCUMENT_ARTIFACT` (bảng điểm, văn bằng, quyết định…), `TIME_PERIOD` (học kỳ,
  năm học…)}.
- `stop = true`: khái niệm quá chung (ví dụ `student`), hoặc bậc vượt ngưỡng (mặc định > 8% số rule).
  Vẫn được hiển thị, nhưng không được lan truyền.
- Bộ từ vựng phải được khóa, kèm hash, trước khi trích rule card. Rule card chỉ được tham chiếu
  `conceptId` có trong bộ đã khóa.

## 5. Rule card (`rules.jsonl`)

```json
{
  "ruleId": "rule:vnu_qd_3626_2022:article_43:clause_2:r1",
  "provision": {"nodeId": "node:vnu_qd_3626_2022:attached_regulation:article_43:clause_2", "documentId": "vnu_qd_3626_2022"},
  "familyNodeId": "node:vnu_qd_3626_2022:attached_regulation:article_43:clause_2",
  "ruleType": "CONDITION",
  "subject": {"conceptIds": ["student"], "quote": Quote},
  "statement": Quote,
  "about": ["graduation_review", "gdqp_an"],
  "conditions": [
    {"quote": Quote, "conceptIds": ["gdqp_an"], "polarity": "REQUIRED"}
  ],
  "thresholds": [
    {"quantity": "gpa_cumulative", "comparator": "GTE", "value": 2.0, "valueMax": null,
     "unit": "POINT_4", "quote": Quote}
  ],
  "consequence": {"quote": Quote, "conceptIds": ["graduation_recognition"]} ,
  "exceptions": [{"quote": Quote, "refersTo": ["node:…"]}],
  "authority": {"conceptIds": ["head_of_unit"], "quote": Quote},
  "deadline": {"value": 1, "unit": "MONTH", "anchor": "BEFORE_SEMESTER", "quote": Quote},
  "reviewStatus": "VALIDATED",
  "provenance": {"model": "deepseek-flash", "promptSha256": "…", "responseSha256": "…", "ledgerId": "…"}
}
```

- **`ruleType`** ∈ {`OBLIGATION`, `PERMISSION`, `PROHIBITION`, `CONDITION`, `THRESHOLD`, `DEADLINE`,
  `PROCEDURE`, `CONSEQUENCE`, `DEFINITION`, `COMPUTATION`, `SCOPE`}.
  - Một family có thể có 0..n rule.
  - Đoạn chỉ mang tính tiêu đề hoặc giới thiệu thì không có rule; đó không phải lỗi.
- **`comparator`** ∈ {`GT`, `GTE`, `LT`, `LTE`, `EQ`, `RANGE`}.
  - `RANGE` dùng `value` và `valueMax`.
  - "không dưới 2,00" → `GTE 2.0`; "dưới 1,0" → `LT 1.0`. Dấu phẩy thập phân tiếng Việt được chuẩn
    hóa khi parse.
- **`unit`** ∈ {`CREDIT`, `POINT_10`, `POINT_4`, `PERCENT`, `SEMESTER`, `ACADEMIC_YEAR`, `YEAR`, `MONTH`,
  `WEEK`, `DAY`, `WORKING_DAY`, `TIMES`, `STUDENTS`, `COUNT`}.
- **`polarity`** ∈ {`REQUIRED`, `FORBIDDEN`, `ALTERNATIVE`}.
- **`anchor`** của thời hạn là chuỗi enum ngắn, ví dụ `BEFORE_SEMESTER`, `AFTER_EXAM`,
  `FROM_DECISION`, `OTHER`.
- **Kiểm cơ học:**
  - Mọi `Quote` hợp lệ theo mục 3.
  - Mọi `conceptId` có trong vocabulary.
  - `value` (và `valueMax`) xuất hiện trong `quote.text` sau khi chuẩn hóa số. Ví dụ "2,00" → 2.0,
    "hai mươi bốn" → 24 theo bảng số đếm có kiểm thử.
  - `quote.nodeId` thuộc family của rule.
  - Mọi node trong `refersTo` tồn tại.
- `reviewStatus` ∈ {`VALIDATED` (qua kiểm cơ học), `AUDITED_OK`, `AUDITED_FIX_REJECTED`}. Một record bị
  audit kết luận sai sẽ bị loại khỏi release; không sửa tay nội dung.

## 6. Dẫn chiếu và ngoại lệ (`references.json`)

```json
{
  "edgeId": "ref:…",
  "relation": "REFERS_TO",
  "source": {"nodeId": "node:…", "documentId": "…"},
  "target": {"nodeId": "node:…", "documentId": "…"},
  "quote": Quote,
  "resolution": "EXPLICIT_SAME_DOCUMENT",
  "provenance": {}
}
```

- `relation` ∈ {`REFERS_TO`, `EXCEPTION_TO`}.
  - `EXCEPTION_TO`: nguồn là điều khoản nêu ngoại lệ; đích là quy định chung bị ngoại lệ.
- `resolution` ∈ {`EXPLICIT_SAME_DOCUMENT` ("khoản 2 Điều này", "Điều 23 của Quy chế này"),
  `EXPLICIT_OTHER_DOCUMENT`, `IMPLICIT_VERIFIED` (LLM chỉ ra, có quote, đích resolve được)}.
- Ứng viên được sinh bằng regex trên Tree (khoảng 46 node có cụm dẫn chiếu tường minh và 16 node có
  cụm ngoại lệ, theo đo ngày 18/10). LLM xác minh và resolve đích. Đích phải tồn tại trong Tree.

## 7. Mapping phiên bản (`alignments.json`)

```json
{
  "alignmentId": "align:…",
  "level": "CLAUSE",
  "older": {"nodeId": "node:vnu_qd_5115_2014:…", "documentId": "vnu_qd_5115_2014"},
  "newer": {"nodeId": "node:vnu_qd_3626_2022:…", "documentId": "vnu_qd_3626_2022"},
  "changeType": "MODIFIED",
  "changes": [
    {"aspect": "THRESHOLD", "before": Quote, "after": Quote,
     "beforeValue": {"comparator": "GTE", "value": 2.0, "unit": "POINT_4"},
     "afterValue": {"comparator": "GTE", "value": 2.5, "unit": "POINT_4"}}
  ],
  "candidateSource": "T143_CLAUSE_PAIR",
  "provenance": {}
}
```

- `level` ∈ {`ARTICLE`, `CLAUSE`, `POINT`}. Hai đầu thuộc hai văn bản khác nhau, cùng level.
  `older` có năm nhỏ hơn.
- `changeType` ∈ {`UNCHANGED` (cùng nội dung quy định, có thể khác chữ), `MODIFIED`, `SPLIT`, `MERGED`}.
  - Khi một node không có cặp, sinh record một đầu với `changeType` ∈ {`ADDED`, `REMOVED`}. Record này
    chỉ có `older` hoặc chỉ có `newer`.
- `aspect` ∈ {`THRESHOLD`, `CONDITION`, `ACTOR`, `AUTHORITY`, `DEADLINE`, `SCOPE`, `PROCEDURE`,
  `CONSEQUENCE`, `OTHER`}.
- Mỗi thay đổi bắt buộc có quote ở bên tương ứng, trừ `ADDED`/`REMOVED`. Không có trường "tóm tắt" tự
  do, vì generator chỉ được thấy quote và giá trị cấu trúc.
- **Ứng viên:**
  - Cặp Điều/Khoản của T143 (`candidates.json`).
  - Thêm top-3 theo cosine vector family giữa các cặp văn bản 2010↔2014, 2014↔2022, 2010↔2022.
  - LLM quyết định khớp/không khớp và điền `changes`.
- **Kiểm cơ học:**
  - Hai đầu khác văn bản.
  - Mỗi node mới có nhiều nhất một `older` cho mỗi văn bản cũ, trừ trường hợp `MERGED`.
  - Giá trị trong `changes` khớp với quote.

## 8. Đồ thị biên dịch (`graph.json`)

- **Node:**
  - `CONCEPT` (id = `conceptId`).
  - `RULE` (id = `ruleId`, kèm `provision.nodeId`).
  - `PROVISION` (id = `nodeId`). Chỉ là điểm neo để resolve về Tree, không mang text.
- **Cạnh:**

  | Cạnh | Nối | Ghi chú |
  |---|---|---|
  | `HAS_RULE` | PROVISION → RULE | |
  | `ABOUT` | RULE → CONCEPT | từ `about`, `subject`, `conditions`, `thresholds.quantity` |
  | `REFERS_TO`, `EXCEPTION_TO` | PROVISION → PROVISION | |
  | `CORRESPONDS_TO` | PROVISION ↔ PROVISION | hai chiều; mang `changeType` |

- **Traversal:**
  - Bỏ CONCEPT có `stop`.
  - Trọng số cạnh khai báo trong config, mặc định chia đều.
  - Báo cáo bậc lớn nhất trong `audit.json`.

## 9. Hợp đồng với Adaptive (nhánh BookRAG, OFF tới gate)

- **Env:**
  - `ADAPTIVE_RULE_GRAPH_BUNDLE=<đường dẫn release>`.
  - `ADAPTIVE_BOOKRAG_ANSWER_PROFILE=RULE_GRAPH_V1`, nghĩa là Plan-and-Solve cộng khối dưới đây.
  - Arm retrieval: `ADAPTIVE_BOOKRAG_RANKING_PROFILE=RULE_GRAPH_EXPAND_V1`.
  - Không set các biến này thì hành vi giữ nguyên như V4 hiện tại.
- **Khối đưa vào prompt** được dựng tất định, chỉ từ node đang nằm trong evidence đã chọn, và tham chiếu
  bằng nhãn evidence:

```json
{
  "ruleCards": [
    {"evidence": "E3", "type": "THRESHOLD", "quantity": "điểm trung bình chung tích lũy",
     "comparator": "≥", "value": "2,00", "unit": "thang 4", "quote": "…không dưới 2,00…",
     "conditions": ["…"], "exceptions": [{"quote": "…", "evidence": "E5"}]}
  ],
  "versionDiff": [
    {"older": "E1 (2014)", "newer": "E4 (2022)", "change": "MODIFIED",
     "aspects": [{"aspect": "THRESHOLD", "before": "…", "after": "…"}]}
  ],
  "references": [{"from": "E2", "to": "E6", "relation": "EXCEPTION_TO"}]
}
```

- **Giới hạn:** tối đa 24 rule card, 12 dòng versionDiff, 12 reference.
  - Ưu tiên theo thứ tự evidence.
  - Quote dài quá 300 ký tự bị cắt ở ranh giới từ, có đánh dấu "…".
- **Verifier** (arm `RULE_CHECK_V1`): với mỗi số trong đáp án gắn nhãn E*, kiểm tra nó khớp ngưỡng của
  rule card cùng evidence. Không khớp thì chuyển thành FAIL có mã lỗi, rồi đi vào repair hiện có.

## 10. Kiểm nội tại (`audit.json`)

| Lớp | Kiểm cơ học | Audit mẫu (agent) | Ngưỡng |
|---|---|---|---|
| Vocabulary | slug duy nhất, alias không trùng giữa concept | toàn bộ concept có bậc ≥ 5 | — |
| Rule card | 100% quote/số/ID hợp lệ | ≥ 120 rule, phân tầng theo `ruleType` và văn bản | precision trường ≥ 0,90 |
| Dẫn chiếu/ngoại lệ | đích tồn tại | toàn bộ | precision ≥ 0,95 |
| Mapping | hai đầu khác văn bản, ràng buộc 1–1 | ≥ 80 cặp, phân tầng theo `changeType` | precision `changeType` ≥ 0,95 |
| Đồ thị | không hub DOCUMENT; bậc lớn nhất; số thành phần liên thông | — | báo cáo |

Thêm: độ phủ ngưỡng, tức tỉ lệ trong 204 node có cụm ngưỡng có ít nhất một `thresholds` hợp lệ. Đây là chỉ
số báo cáo, không phải gate.
